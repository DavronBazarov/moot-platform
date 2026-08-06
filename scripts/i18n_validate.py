"""Tarjima kataloglarini tekshiradi: o'rin egallari va HTML teglar mosligi.

Yetishmayotgan yoki ortiqcha `%(nom)s` — ish vaqtida `KeyError`/`ValueError` beradi,
shuning uchun bu tekshiruv `make check` ning bir qismi bo'lishi kerak.

Ishlatish (konteyner ichida):
    python scripts/i18n_validate.py
"""

import pathlib
import re
import sys

import polib

PLACEHOLDER = re.compile(r"%\((\w+)\)[sd]")
HTML_TAG = re.compile(r"</?([a-zA-Z][a-zA-Z0-9]*)")
LANGUAGES = ("uz", "ru")


def check_language(language: str) -> list[str]:
    path = pathlib.Path(f"locale/{language}/LC_MESSAGES/django.po")
    problems: list[str] = []
    po = polib.pofile(str(path))
    for entry in po:
        if not entry.msgid:
            continue
        sources = [entry.msgid] + ([entry.msgid_plural] if entry.msgid_plural else [])
        expected = set()
        for source in sources:
            expected |= set(PLACEHOLDER.findall(source))
        expected_tags = sorted(HTML_TAG.findall(entry.msgid))

        targets = list(entry.msgstr_plural.values()) if entry.msgid_plural else [entry.msgstr]
        for target in targets:
            if not target:
                continue
            found = set(PLACEHOLDER.findall(target))
            if found != expected:
                problems.append(
                    f"[{language}] o'rin egasi mos emas: {entry.msgid!r}\n"
                    f"    kutilgan: {sorted(expected)} · topilgan: {sorted(found)}"
                )
            if sorted(HTML_TAG.findall(target)) != expected_tags and entry.msgid_plural is None:
                problems.append(
                    f"[{language}] HTML teglar mos emas: {entry.msgid!r}\n"
                    f"    kutilgan: {expected_tags} · topilgan: {sorted(HTML_TAG.findall(target))}"
                )
    empty = [e for e in po if e.msgid and not (e.msgstr or e.msgstr_plural)]
    if empty:
        listed = ", ".join(repr(e.msgid[:40]) for e in empty[:5])
        problems.append(f"[{language}] {len(empty)} ta tarjimasiz yozuv: {listed}")

    # `msgmerge` yangi matnni o'xshashiga taxminan moslab "fuzzy" deb belgilaydi.
    # Bunday yozuvni gettext ISHLATMAYDI — sahifada ingliz matni chiqadi, va
    # taxminiy moslik ko'pincha butunlay boshqa ma'noni beradi. Jimgina o'tmasin.
    fuzzy = [e for e in po if e.msgid and "fuzzy" in e.flags]
    if fuzzy:
        listed = ", ".join(repr(e.msgid[:40]) for e in fuzzy[:5])
        problems.append(
            f"[{language}] {len(fuzzy)} ta fuzzy yozuv (gettext ularni ishlatmaydi): {listed}"
        )
    return problems


def main() -> None:
    problems: list[str] = []
    for language in LANGUAGES:
        problems += check_language(language)
    if problems:
        print("\n".join(problems))
        print(f"\nJAMI {len(problems)} ta muammo")
        sys.exit(1)
    print("Tarjima kataloglari toza: o'rin egallari va HTML teglar mos")


if __name__ == "__main__":
    main()
