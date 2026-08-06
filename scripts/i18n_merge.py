"""Agentlar tayyorlagan tarjimalarni .po kataloglariga yozadi.

Kirish: `<papka>/chunk_NN.out.json` — [{"i": 12, "uz": "...", "ru": "..."}, ...]
Ko'plikli yozuvlar uchun: {"uz": ["..."], "ru": ["...", "...", "..."]}

Ishlatish (konteyner ichida):
    python scripts/i18n_merge.py <papka>
"""

import json
import pathlib
import sys

import polib

# Django ushbu tillar uchun sarlavhada e'lon qiladigan shakllar soni
PLURAL_SLOTS = {"uz": 1, "ru": 4, "en": 2}
LANGUAGE_NAMES = {"uz": "Uzbek", "ru": "Russian", "en": "English"}


def normalise(po: polib.POFile, language: str) -> None:
    """Sarlavhani to'g'irlaydi va ko'plik uyalarini nplurals ga moslaydi."""
    slots = PLURAL_SLOTS[language]
    po.metadata["Language"] = language
    po.metadata["Project-Id-Version"] = "International Digital Law Moot"
    po.metadata["Language-Team"] = LANGUAGE_NAMES[language]
    po.metadata["Last-Translator"] = "IDL Moot Platform"
    # xgettext har doim 2 ta uya yozadi; sarlavhadagi nplurals bilan moslaymiz
    for entry in po:
        if not entry.msgid_plural:
            continue
        current = dict(entry.msgstr_plural)
        entry.msgstr_plural = {n: current.get(n, current.get(0, "")) for n in range(slots)}
    if po.header and "fuzzy" in po.metadata.get("#", ""):
        po.metadata.pop("#", None)


def main() -> None:
    folder = pathlib.Path(sys.argv[1])
    translations: dict[int, dict] = {}
    for path in sorted(folder.glob("chunk_*.out.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            translations[int(row["i"])] = row
    print(f"{len(translations)} ta tarjima o'qildi")

    for language in ("uz", "ru", "en"):
        po_path = pathlib.Path(f"locale/{language}/LC_MESSAGES/django.po")
        po = polib.pofile(str(po_path))
        normalise(po, language)
        filled = 0
        for index, entry in enumerate(po):
            if not entry.msgid:
                continue
            row = translations.get(index)
            if language == "en":
                # Manba matn allaqachon ingliz tilida — bo'sh msgstr msgid ga qaytadi
                continue
            if not row:
                continue
            value = row.get(language)
            if not value:
                continue
            if entry.msgid_plural:
                forms = value if isinstance(value, list) else [value]
                slots = PLURAL_SLOTS[language]
                forms = (forms + [forms[-1]] * slots)[:slots]
                entry.msgstr_plural = dict(enumerate(forms))
            else:
                if isinstance(value, list):
                    value = value[0]
                entry.msgstr = value
            entry.flags = [f for f in entry.flags if f != "fuzzy"]
            filled += 1
        po.save(str(po_path))
        total = len([e for e in po if e.msgid])
        print(f"{language}: {filled}/{total} to'ldirildi → {po_path}")


if __name__ == "__main__":
    main()
