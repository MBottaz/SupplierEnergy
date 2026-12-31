#!/usr/bin/env python3
"""Consistency checks for the documentation tree (pure stdlib, no network).

Run by `just docs-check`, part of `just check`:
- every card in `docs/todo/` appears exactly once in `docs/todo/index.md`;
- every file in `docs/architecture/` is linked from `docs/index.md`;
- no markdown file links to a missing relative path.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def check_todo_index() -> list[str]:
    errors: list[str] = []
    index = (DOCS / "todo" / "index.md").read_text()
    listed = re.findall(r"\]\(([^)]+)\.md\)", index)
    for slug in listed:
        if list(listed).count(slug) > 1:
            errors.append(f"todo/index.md lists {slug} more than once")
    cards = {p.stem for p in (DOCS / "todo").glob("*.md")} - {"index"}
    for missing in sorted(cards - set(listed)):
        errors.append(f"todo/{missing}.md is not listed in todo/index.md")
    for extra in sorted(set(listed) - cards):
        errors.append(f"todo/index.md lists {extra}, which has no card")
    return errors


def check_architecture_index() -> list[str]:
    index = (DOCS / "index.md").read_text()
    return [
        f"architecture/{p.name} is not linked from docs/index.md"
        for p in sorted((DOCS / "architecture").glob("*.md"))
        if p.name != "index.md" and p.name not in index
    ]


def check_relative_links() -> list[str]:
    errors: list[str] = []
    for path in sorted(DOCS.rglob("*.md")):
        for target in re.findall(r"\]\(([^)#:]+)\)", path.read_text()):
            if not target or target.startswith("/"):
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                rel = path.relative_to(ROOT)
                errors.append(f"{rel}: broken link {target}")
    return errors


def main() -> int:
    errors = check_todo_index() + check_architecture_index() + check_relative_links()
    for error in errors:
        print(f"docs: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
