"""Tarjima uchun .po dan matnlarni ajratib, bo'laklarga bo'ladi.

Ishlatish (konteyner ichida):
    python scripts/i18n_extract.py <chunk_soni> <chiqish_papkasi>
"""

import json
import pathlib
import sys

import polib

PO_TEMPLATE = "locale/uz/LC_MESSAGES/django.po"


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit("Ishlatish: python scripts/i18n_extract.py <chunk_soni> <chiqish_papkasi>")
    chunks = int(sys.argv[1])
    out_dir = pathlib.Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    po = polib.pofile(PO_TEMPLATE)
    entries = []
    for index, entry in enumerate(po):
        if not entry.msgid:
            continue
        item = {
            "i": index,
            "id": entry.msgid,
            "ref": entry.occurrences[0][0] if entry.occurrences else "",
        }
        if entry.msgid_plural:
            item["plural"] = entry.msgid_plural
        entries.append(item)

    size = (len(entries) + chunks - 1) // chunks
    for number in range(chunks):
        part = entries[number * size : (number + 1) * size]
        if not part:
            continue
        path = out_dir / f"chunk_{number + 1:02d}.json"
        path.write_text(json.dumps(part, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{path} — {len(part)} ta matn")
    print(f"jami: {len(entries)}")


if __name__ == "__main__":
    main()
