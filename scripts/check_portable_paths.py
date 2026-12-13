#!/usr/bin/env python3
"""Refuse tracked text that only makes sense on the machine that wrote it.

Every tracked file of this repository is public, and most are served as the site. A retained record, a recipe or a
comment that names a person's home directory, a cluster storage path, a local capture folder or an unpublished
working-notes path tells a reader nothing they can use and ties the file to one machine. This check reads every
tracked UTF-8 file, as written and with JSON's escaped slashes undone, and reports each file, line and rule. GitHub's
hosted-runner home (`/home/runner`) is a public, shared path and passes.

    python3 scripts/check_portable_paths.py [<repo root>]     exit 0 clean, 1 on any finding, 2 when it cannot run
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("home directory of a named user", re.compile(r"/home/(?!runner/)[A-Za-z][\w.-]*/|/Users/[A-Za-z][\w.-]*/")),
    ("cluster storage path", re.compile(r"(?<![\w.])/blue/[a-z]")),
    ("local capture folder", re.compile(r"(?:^|[^\w])_raw/")),
    ("unpublished working-notes path", re.compile(r"\bresearch/\d{3,}")),
    (
        "sentence naming an operator of this organisation",
        re.compile(r"\b(?:run|maintained|operated|owned)\s+by\s+probity\b", re.IGNORECASE),
    ),
)

#: The rule table itself and its tests hold the patterns.
SELF = frozenset({"scripts/check_portable_paths.py", "tests/test_portable_paths.py"})


def findings(path: str, text: str) -> list[tuple[str, int, str]]:
    """Each (path, line, rule) the text breaks, read as written and with JSON slash escapes undone."""
    out: list[tuple[str, int, str]] = []
    for view in {text, text.replace("\\/", "/")}:
        for number, line in enumerate(view.splitlines(), 1):
            for label, rx in RULES:
                if rx.search(line) and (path, number, label) not in out:
                    out.append((path, number, label))
    return sorted(out)


def tracked(root: pathlib.Path) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True
    )
    return [p for p in proc.stdout.decode("utf-8", "surrogateescape").split("\0") if p]


def check_tree(root: pathlib.Path) -> list[tuple[str, int, str]]:
    out: list[tuple[str, int, str]] = []
    for rel in tracked(root):
        if rel in SELF:
            continue
        p = root / rel
        if p.is_symlink() or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # images, fonts, archives: no text to read
        out.extend(findings(rel, text))
    return out


def main(argv: list[str]) -> int:
    root = pathlib.Path(argv[0] if argv else ".").resolve()
    try:
        found = check_tree(root)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"check_portable_paths: could not read the tree: {exc}", file=sys.stderr)
        return 2
    for path, line, label in found:
        print(f"{path}:{line}: {label}")
    if found:
        print(f"check_portable_paths: {len({f[0] for f in found})} file(s) refused", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
