"""Shablonlarda ishlatilgan har bir ikonka nomi registrda borligini tekshiradi.

`{% icon %}` tegi noma'lum nomda jimgina bo'sh qaytaradi — ya'ni xato ko'rinmaydi
va test ham tutmaydi. Shu sabab bu tekshiruv `make check` tarkibiga kiradi.

Ishlatish (konteyner ichida):
    python scripts/check_icons.py
"""

import pathlib
import re
import sys

ICON_CALL = re.compile(r'\{%\s*icon\s+"([a-z0-9-]+)"')


def main() -> None:
    from apps.common.templatetags.icons import ICONS

    used: dict[str, list[str]] = {}
    for path in pathlib.Path("templates").rglob("*.html"):
        for name in ICON_CALL.findall(path.read_text(encoding="utf-8")):
            used.setdefault(name, []).append(str(path))

    missing = {name: files for name, files in used.items() if name not in ICONS}
    if missing:
        for name, files in sorted(missing.items()):
            extra = f" (+{len(files) - 1})" if len(files) > 1 else ""
            print(f"YO'Q: {name!r} — {files[0]}{extra}")
        print(f"\n{len(missing)} ta noma'lum ikonka nomi")
        sys.exit(1)

    unused = sorted(set(ICONS) - set(used))
    print(f"{len(used)} ta ikonka ishlatilgan, hammasi registrda mavjud")
    if unused:
        print(f"registrda ishlatilmagan: {', '.join(unused)}")


if __name__ == "__main__":
    import os

    # `python scripts/check_icons.py` da sys.path[0] — `scripts/`, loyiha ildizi emas
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
    django.setup()
    main()
