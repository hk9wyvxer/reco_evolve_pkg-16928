#!/usr/bin/env python3
"""Minimal unified diff applier for environments without git or patch.

Handles the patch shape used in this repository: modified text files
with context hunks, no binary content, no renames.
"""

import re
import sys
from pathlib import Path


def parse_hunks(lines):
    files = []
    current = None
    hunk = None
    for line in lines:
        if line.startswith("diff --git "):
            current = {"path": None, "hunks": []}
            files.append(current)
            hunk = None
        elif line.startswith("+++ b/") and current is not None:
            current["path"] = line[6:].strip()
        elif line.startswith("@@ ") and current is not None:
            match = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            hunk = {"old_start": int(match.group(1)), "lines": []}
            current["hunks"].append(hunk)
        elif hunk is not None and line[:1] in (" ", "+", "-", "\\"):
            hunk["lines"].append(line)
    return files


def apply_file(root, entry):
    target = root / entry["path"]
    original = target.read_text(encoding="utf-8").splitlines(keepends=True)
    output = []
    cursor = 0
    for hunk in entry["hunks"]:
        start = max(hunk["old_start"] - 1, 0)
        output.extend(original[cursor:start])
        cursor = start
        for line in hunk["lines"]:
            tag, body = line[:1], line[1:]
            if not body.endswith("\n"):
                body += "\n"
            if tag == " ":
                if cursor >= len(original) or original[cursor] != body:
                    raise SystemExit("context mismatch in " + entry["path"])
                output.append(body)
                cursor += 1
            elif tag == "-":
                if cursor >= len(original) or original[cursor] != body:
                    raise SystemExit("removal mismatch in " + entry["path"])
                cursor += 1
            elif tag == "+":
                output.append(body)
    output.extend(original[cursor:])
    target.write_text("".join(output), encoding="utf-8")


def main(argv):
    if len(argv) != 3:
        raise SystemExit("usage: apply_patch.py ROOT PATCH")
    root = Path(argv[1])
    patch_lines = Path(argv[2]).read_text(encoding="utf-8").splitlines(keepends=True)
    for entry in parse_hunks(patch_lines):
        if entry["path"]:
            apply_file(root, entry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
