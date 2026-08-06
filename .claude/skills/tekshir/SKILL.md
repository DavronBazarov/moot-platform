---
name: tekshir
description: moot-platform sifat tekshiruvi — ruff, migratsiya, pytest va xavfsizlik invariantlarini tekshirish; commit oldidan yoki "tekshir" deyilganda ishlatiladi
---

# Sifat tekshiruvi

/home/dev1/moot-platform da quyidagilarni KETMA-KET bajar va natijani hisobot qil:

1. `docker compose run --rm web ruff check .` va `ruff format --check .`
2. `docker compose run --rm web python manage.py makemigrations --check --dry-run` — yangi migratsiya qolmagan bo'lishi kerak
3. `docker compose run --rm web pytest` — barcha testlar
4. Xavfsizlik invariantlari (CLAUDE.md) bo'yicha diff tekshiruvi:
   - hakam template/viewlarida `team.name`/`institution` ishlatilmaganmi (faqat `anonymous_code`)
   - yangi FileField/media URL ochiq serve qilinmayaptimi (private download view orqalimi)
   - yangi view permission mixin bilan himoyalanganmi
   - muhim amalga `log_action` qo'shilganmi

Xato topilsa: avval tuzat, keyin qayta tekshir. Hammasi yashil bo'lgandagina "tayyor" deb hisobla.
Hisobot o'zbek tilida, qisqa: nima o'tdi, nima tuzatildi.
