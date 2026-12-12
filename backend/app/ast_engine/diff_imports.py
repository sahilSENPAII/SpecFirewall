"""Check imports and dependency declarations on added lines of unified diffs."""

from fnmatch import fnmatchcase
from pathlib import PurePosixPath
import re
from typing import Any

from tree_sitter import Language, Parser
import tree_sitter_python
import tree_sitter_typescript

from app.ast_engine.diff import Hunk, parse

LANGUAGES = {
    "python": Language(tree_sitter_python.language()),
    "typescript": Language(tree_sitter_typescript.language_typescript()),
    "tsx": Language(tree_sitter_typescript.language_tsx()),
}


def _imports(hunk: Hunk, language: str):
    # Tree-sitter recovers import nodes even in fragments with incomplete outer scopes.
    source = "\n".join(hunk.new_lines).encode()
    stack = [Parser(LANGUAGES[language]).parse(source).root_node]
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.named_children))
        if language == "python" and node.type in ("import_statement", "import_from_statement"):
            base = node.child_by_field_name("module_name")
            prefix = base.text.decode() if base else ""
            if base and not node.children_by_field_name("name"):
                yield prefix, hunk.new_start + base.start_point.row
            for name in node.children_by_field_name("name"):
                target = name.child_by_field_name("name") or name
                module = ".".join(filter(None, (prefix, target.text.decode())))
                yield module, hunk.new_start + target.start_point.row
        elif language != "python":
            target = None
            if node.type in ("import_statement", "export_statement", "import_require_clause"):
                target = node.child_by_field_name("source")
            elif node.type == "call_expression":
                callee = node.child_by_field_name("function")
                args = node.child_by_field_name("arguments")
                if callee and callee.text in (b"require", b"import") and args and args.named_children:
                    target = args.named_children[0]
            if target and target.type == "string":
                yield target.text.decode()[1:-1], hunk.new_start + target.start_point.row


def _dependencies(hunk: Hunk, filename: str):
    if filename != "package.json":
        for line, text in hunk.added:
            match = re.match(r"\s*([\w.-]+)(?=\s|[<>=!~;@\[]|$)", text)
            if match:
                yield match[1].lower(), line
        return

    # Require a visible dependency section. A script named "axios" is not a dependency.
    section = re.compile(r'"(?:dependencies|devDependencies|optionalDependencies|peerDependencies)"\s*:\s*\{')
    inside = False
    for offset, text in enumerate(hunk.new_lines):
        for token in re.finditer(r'"(?:[^"\\]|\\.)*"\s*:\s*\{?|\}', text):
            if token[0] == "}":
                inside = False
            elif token[0].endswith("{"):
                inside = bool(section.fullmatch(token[0]))
            elif inside:
                yield token[0].split('"')[1], hunk.new_start + offset


def check(diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings = []
    for file in parse(diff):
        path = PurePosixPath(file.path)
        requirements = fnmatchcase(path.name, "requirements*.txt")
        manifest = requirements or path.name == "package.json"
        if requirements or path.suffix == ".py":
            language = "python"
        elif manifest or path.suffix in {".ts", ".tsx", ".js", ".jsx", ".mts", ".cts"}:
            language = "typescript"
        else:
            continue
        applicable = [
            rule for rule in rules
            if rule.get("kind") in ("forbidden_import", "banned_package")
            and (not manifest or rule["kind"] == "banned_package")
            and rule.get("language", language) == language
            and not (rule.get("except_prefix") and file.path.startswith(rule["except_prefix"]))
            and any(fnmatchcase(file.path, g) or fnmatchcase(file.path, g.removeprefix("**/")) for g in rule["paths"])
        ]
        for hunk in file.hunks:
            if not applicable or not hunk.added:
                continue
            added = dict(hunk.added)
            parser = "tsx" if path.suffix in (".tsx", ".jsx") else language
            references = _dependencies(hunk, path.name) if manifest else _imports(hunk, parser)
            seen = set()
            for module, line in references:
                if line not in added:
                    continue
                for rule in applicable:
                    banned = rule["module"]
                    separator = "." if language == "python" else "/"
                    if module != banned and (manifest or not module.startswith(banned + separator)):
                        continue
                    key = (rule["rule_id"], line)
                    if key in seen:
                        continue
                    seen.add(key)
                    findings.append({
                        **{field: rule[field] for field in ("rule_id", "adr_page_id", "severity", "quote")},
                        "file": file.path, "line": line, "message": f"{banned} is forbidden in {file.path}.",
                    })
    return findings


def inspect_imports(unified_diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return check(unified_diff, rules)
