#!/usr/bin/env python
"""Catch CSS classes that are written in a template but never reach the stylesheet.

Tailwind only emits a rule for a class it actually finds while scanning the
sources. A class that does not exist — a typo (`rounded-car`), a token that was
renamed (`rounded-2xl` after the radius moved into the switchboard), or a name
someone invented (`text-ink`) — is dropped **silently**. The page still renders,
still returns 200, and every test still passes; the element simply loses its
styling, and nobody finds out until a human opens that exact page.

This check reverses the direction: it takes every literal class written in a
template and asks whether the compiled stylesheet contains a rule for it.

What it deliberately ignores:

* fragments containing `{%` / `{{` — those are built at render time and cannot be
  resolved statically. Template tags are stripped **before** the class attributes
  are matched, which keeps both branches of an inline `{% if %}` (they both end up
  on a page, so both must be checked) and also survives a tag that contains its
  own quotes — `{% if x == "done" %}` would otherwise cut the attribute in half;
* classes listed in ``RUNTIME_CLASSES`` — Flowbite adds and removes these from
  the DOM itself, so they can legitimately be absent from the templates' own
  compiled output;
* classes used as JavaScript hooks — if a name appears inside a `querySelector`,
  `classList` or `getElementsByClassName` call anywhere in the templates or in
  `static/js/`, it is a handle for scripting, not a request for styling.

Run standalone or via `make check`. Needs `static/css/app.css` to be built first
(`npm run build`), otherwise there is nothing to compare against.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "static" / "css" / "app.css"
TEMPLATE_DIRS = [ROOT / "templates", ROOT / "apps"]

# Flowbite toggles these itself (drawer, collapse, dropdown, modal, tabs). They
# may appear in a template without a matching rule in our own build.
RUNTIME_CLASSES = {"hidden", "block", "show", "js"}

# Email templates are rendered inside a mail client, which never loads app.css —
# they carry inline styles and are not part of this contract.
SKIP_DIRS = {"emails"}

CLASS_ATTR = re.compile(r'class="([^"]*)"', re.DOTALL)
TEMPLATE_TAG = re.compile(r"\{%.*?%\}|\{\{.*?\}\}|\{#.*?#\}", re.DOTALL)
JS_HOOK = re.compile(r"""[.#]?([A-Za-z_][\w-]*)["'\)]""")
JS_CALL = re.compile(
    r"""(?:querySelector(?:All)?|getElementsByClassName|closest|matches|classList\.(?:add|remove|toggle|contains))\(([^)]*)\)"""
)


def escape_for_css(name: str) -> str:
    """Return the class name as Tailwind writes it into a selector.

    Tailwind escapes every character that is not valid in a bare identifier, and
    a leading digit gets the hexadecimal form: `2xl:px-16` is written as
    `.\\32 xl\\:px-16`, which a naive `"." + name` search would never find.
    """
    out = []
    for i, ch in enumerate(name):
        if ch.isalnum() or ch in "-_":
            if i == 0 and ch.isdigit():
                out.append(f"\\3{ch} ")
            else:
                out.append(ch)
        else:
            out.append("\\" + ch)
    return "".join(out)


def candidates(text: str) -> set[str]:
    """Every literal class token in a template."""
    found: set[str] = set()
    for attr in CLASS_ATTR.findall(TEMPLATE_TAG.sub(" ", text)):
        for token in attr.split():
            if "{" in token or "}" in token or "|" in token:
                continue
            found.add(token)
    return found


def js_hooks() -> set[str]:
    """Class names a script looks up — handles, not styling."""
    hooks: set[str] = set()
    sources = list((ROOT / "static" / "js").rglob("*.js"))
    for base in TEMPLATE_DIRS:
        sources += list(base.rglob("*.html"))
    for path in sources:
        text = path.read_text(encoding="utf-8")
        for argument in JS_CALL.findall(text):
            for match in JS_HOOK.finditer(argument + '"'):
                hooks.add(match.group(1))
    return hooks


def main() -> None:
    if not CSS.exists():
        print(f"ERROR: {CSS.relative_to(ROOT)} not found — run `npm run build` first.")
        sys.exit(1)

    css = CSS.read_text(encoding="utf-8")
    ignored = RUNTIME_CLASSES | js_hooks()
    missing: dict[str, list[str]] = {}

    for base in TEMPLATE_DIRS:
        for path in sorted(base.rglob("*.html")):
            if SKIP_DIRS & set(path.parts):
                continue
            for name in candidates(path.read_text(encoding="utf-8")):
                if name in ignored:
                    continue
                if f".{escape_for_css(name)}" in css:
                    continue
                missing.setdefault(name, []).append(str(path.relative_to(ROOT)))

    if not missing:
        print("check_classes: OK — every class written in a template exists in app.css")
        return

    print("Classes with no rule in static/css/app.css (they render unstyled):\n")
    for name in sorted(missing):
        files = missing[name]
        shown = ", ".join(files[:3])
        more = f" (+{len(files) - 3})" if len(files) > 3 else ""
        print(f"  {name}\n      {shown}{more}")
    print(f"\n{len(missing)} unknown class(es).")
    sys.exit(1)


if __name__ == "__main__":
    main()
