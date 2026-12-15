"""Unified-diff parser shared by the Tier 1 checks."""

from dataclasses import dataclass, field
import re
from typing import Literal

HUNK_HEADER = re.compile(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class Hunk:
    new_start: int
    # The new side of the hunk (context and added lines), starting at line new_start of the new file.
    new_lines: list[str] = field(default_factory=list)
    # (new-file line number, text) of each added line.
    added: list[tuple[int, str]] = field(default_factory=list)


@dataclass
class FileDiff:
    path: str
    status: Literal["added", "modified", "deleted"]
    hunks: list[Hunk] = field(default_factory=list)


def parse(unified_diff: str) -> list[FileDiff]:
    """Raise ValueError when added code sits outside a valid hunk, so unchecked code never passes."""
    if unified_diff.strip() and not re.search(r"^(diff |--- |\+\+\+ |Binary files )", unified_diff, re.MULTILINE):
        raise ValueError("not a unified diff")
    files: list[FileDiff] = []
    old_path = ""
    old_left = new_left = 0
    # Not splitlines(): it also splits on form feeds and U+2028, which git counts as part of the line.
    for line in re.split(r"\r?\n", unified_diff):
        # Inside a hunk the header counts decide what a line is, so a removed "-- comment" is never a file header.
        if old_left > 0 or new_left > 0:
            if line.startswith("\\"):
                continue
            tag, text = line[:1], line[1:]
            if tag not in ("", " ", "+", "-"):
                raise ValueError("a hunk is shorter than its @@ header says")
            if tag != "+":
                old_left -= 1
            if tag != "-":
                new_left -= 1
                hunk = files[-1].hunks[-1]
                hunk.new_lines.append(text)
                if tag == "+":
                    hunk.added.append((hunk.new_start + len(hunk.new_lines) - 1, text))
        elif line.startswith("--- "):
            old_path = line[4:].split("\t")[0]
        elif line.startswith("+++ "):
            new_path = line[4:].split("\t")[0]
            if old_path == "/dev/null":
                files.append(FileDiff(new_path.removeprefix("b/"), "added"))
            elif new_path == "/dev/null":
                files.append(FileDiff(old_path.removeprefix("a/"), "deleted"))
            else:
                files.append(FileDiff(new_path.removeprefix("b/"), "modified"))
        elif files and (match := HUNK_HEADER.match(line)):
            old_left, new_left = int(match[1] or 1), int(match[3] or 1)
            files[-1].hunks.append(Hunk(int(match[2])))
        elif line.startswith("+"):
            raise ValueError("an added line is outside the hunk its @@ header describes")
    return files
