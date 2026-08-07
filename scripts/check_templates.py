#!/usr/bin/env python
"""Catch template mistakes that render as visible text instead of failing.

Django's `{# … #}` comment is **single-line only**. A comment that wraps onto a
second line is not a comment at all — the rest of it is printed straight onto the
page, and nothing in the test suite notices because the page still returns 200.
This has already shipped to a rendered page twice in this project, so it is
checked rather than remembered. Use `{% comment %}…{% endcomment %}` for anything
that does not fit on one line.

Run standalone or via `make check`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_ROOTS = [ROOT / "templates", ROOT / "apps"]


def unclosed_comments(path: Path) -> list[tuple[int, str]]:
    """Lines that open `{#` without closing it before the line ends."""
    found = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        start = line.find("{#")
        if start != -1 and "#}" not in line[start:]:
            found.append((number, line.strip()))
    return found


def main() -> int:
    problems: list[str] = []
    checked = 0
    for root in TEMPLATE_ROOTS:
        for path in sorted(root.rglob("*.html")):
            if "node_modules" in path.parts:
                continue
            checked += 1
            for number, text in unclosed_comments(path):
                relative = path.relative_to(ROOT)
                problems.append(f"  {relative}:{number}\n      {text[:100]}")

    if problems:
        print(f"{len(problems)} ta yopilmagan `{{#` izoh — ular sahifada matn bo'lib chiqadi:")
        print("\n".join(problems))
        print("\n`{% comment %}` … `{% endcomment %}` ishlating.")
        return 1

    print(f"{checked} ta shablon tekshirildi, yopilmagan izoh yo'q")
    return 0


if __name__ == "__main__":
    sys.exit(main())
