"""Required-call, raw SQL and schema-break checks on the added code of a unified diff."""

import ast
from fnmatch import fnmatch
import re
import textwrap
from typing import Any

from tree_sitter import Language, Parser
import tree_sitter_typescript

from app.ast_engine.diff import parse

TYPESCRIPT = Parser(Language(tree_sitter_typescript.language_typescript()))
SCHEMA_BREAK = re.compile(
    r"\bDROP\s+(TABLE|COLUMN)\b|\bRENAME\s+(COLUMN|TABLE|TO)\b|\bALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE\b",
    re.IGNORECASE,
)

# A parsed fragment is (functions, calls) with positions as (line, column), line 1 being the fragment's first line:
# functions are (name, start, end) and calls are (callee, start, end, sql_is_dynamic).


def _python(source: str) -> tuple[list, list] | None:
    try:
        tree = ast.parse(textwrap.dedent(source))
    except SyntaxError:
        return None
    functions, calls = [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append((node.name, (node.lineno, node.col_offset), (node.end_lineno, node.end_col_offset)))
        elif isinstance(node, ast.Call):
            sql = node.args[0] if node.args else None
            dynamic = (
                isinstance(sql, ast.JoinedStr) and any(isinstance(part, ast.FormattedValue) for part in sql.values)
                or isinstance(sql, ast.BinOp) and isinstance(sql.op, (ast.Mod, ast.Add))
                or isinstance(sql, ast.Call) and isinstance(sql.func, ast.Attribute) and sql.func.attr == "format"
            )
            calls.append((ast.unparse(node.func), (node.lineno, node.col_offset), (node.end_lineno, node.end_col_offset), dynamic))
    return functions, calls


def _typescript(source: str) -> tuple[list, list] | None:
    # Class members only parse inside a class body.
    for offset, text in ((0, source), (1, f"class Fragment {{\n{source}\n}}")):
        tree = TYPESCRIPT.parse(text.encode())
        if not tree.root_node.has_error:
            break
    else:
        return None
    functions, calls = [], []
    nodes = [tree.root_node]
    while nodes:
        node = nodes.pop()
        nodes.extend(node.children)
        start = (node.start_point.row + 1 - offset, node.start_point.column)
        end = (node.end_point.row + 1 - offset, node.end_point.column)
        value = node.child_by_field_name("value") if node.type == "variable_declarator" else None
        if node.type in ("function_declaration", "generator_function_declaration", "method_definition") or (
            value is not None and value.type in ("arrow_function", "function_expression")
        ):
            functions.append((node.child_by_field_name("name").text.decode(), start, end))
        elif node.type == "call_expression":
            arguments = node.child_by_field_name("arguments").named_children
            sql = arguments[0] if arguments else None
            dynamic = sql is not None and (
                sql.type == "template_string" and any(part.type == "template_substitution" for part in sql.named_children)
                or sql.type == "binary_expression" and sql.child_by_field_name("operator").type == "+"
            )
            calls.append(("".join(node.child_by_field_name("function").text.decode().split()), start, end, dynamic))
    return functions, calls


def _calls(callee: str, names: list[str]) -> bool:
    return any(callee == name or callee.endswith("." + name) for name in names)


def _finding(rule: dict[str, Any], path: str, line: int, message: str) -> dict[str, Any]:
    return {
        "rule_id": rule["rule_id"],
        "adr_page_id": rule["adr_page_id"],
        "severity": rule["severity"],
        "file": path,
        "line": line,
        "message": message,
        "quote": rule["quote"],
    }


def check(diff: str, rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply required_call, raw_sql and schema_break rules to the added code; other rule kinds are ignored."""
    findings = []
    for file in parse(diff):
        file_rules = [
            rule
            for rule in rules
            if rule.get("kind") in ("required_call", "raw_sql", "schema_break")
            and any(fnmatch(file.path, glob) or fnmatch(file.path, glob.removeprefix("**/")) for glob in rule["paths"])
        ]
        for hunk in file.hunks:
            if not file_rules or not hunk.added:
                continue
            if file.path.endswith(".sql"):
                for line, text in hunk.added:
                    if match := SCHEMA_BREAK.search(text.split("--")[0]):
                        statement = " ".join(match[0].split())
                        findings += [
                            _finding(rule, file.path, line, f"The migration adds {statement}, which breaks the existing schema.")
                            for rule in file_rules
                            if rule["kind"] == "schema_break"
                        ]
                continue
            parser = _python if file.path.endswith(".py") else _typescript if file.path.endswith(".ts") else None
            if parser is None:
                continue
            lines = hunk.new_lines
            indexes = [line - hunk.new_start for line, _ in hunk.added]
            # Unchanged context at the hunk's edges can cut a construct in half: drop it, never an added line, until the
            # fragment parses, keeping as much as possible. If nothing parses, the hunk is skipped.
            windows = sorted(
                ((first, last) for first in range(indexes[0] + 1) for last in range(indexes[-1] + 1, len(lines) + 1)),
                key=lambda window: window[0] - window[1],
            )
            for first, last in windows:
                if code := parser("\n".join(lines[first:last])):
                    break
            else:
                continue
            functions, calls = code
            added = {line for line, _ in hunk.added}
            to_file = hunk.new_start + first - 1
            for rule in file_rules:
                if rule["kind"] == "raw_sql":
                    for callee, start, end, dynamic in calls:
                        if dynamic and _calls(callee, rule["calls"]) and added & set(range(start[0] + to_file, end[0] + to_file + 1)):
                            message = f"{callee} is called with SQL built from strings instead of parameters."
                            findings.append(_finding(rule, file.path, start[0] + to_file, message))
                elif rule["kind"] == "required_call":
                    for name, start, end in functions:
                        if name not in rule["functions"] or not added & set(range(start[0] + to_file, end[0] + to_file + 1)):
                            continue
                        if file.path.endswith(".py") and file.status != "added":
                            # Python has no closing brace: the body is complete only if a later code line dedents to the def.
                            indent = len(lines[first + start[0] - 1]) - len(lines[first + start[0] - 1].lstrip())
                            if not any(
                                line.strip() and not line.lstrip().startswith("#") and len(line) - len(line.lstrip()) <= indent
                                for line in lines[first + end[0] :]
                            ):
                                continue
                        inside = sorted((call_start, callee) for callee, call_start, call_end, _ in calls if start <= call_start and call_end <= end)
                        required = next((position for position, callee in inside if _calls(callee, [rule["call"]])), None)
                        gateway = next(((position, callee) for position, callee in inside if _calls(callee, rule.get("before", []))), None)
                        if required is None:
                            message = f"{name} does not call {rule['call']}."
                        elif gateway is not None and gateway[0] < required:
                            message = f"{name} calls {gateway[1]} before {rule['call']}."
                        else:
                            continue
                        findings.append(_finding(rule, file.path, start[0] + to_file, message))
    return findings
