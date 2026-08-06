---
name: faza
description: PLAN.md dagi navbatdagi fazani parallel agentlar bilan bajarish — moot-platform loyihasida yangi faza boshlashda yoki "keyingi faza" deyilganda ishlatiladi
---

# Faza bajarish tartibi

`/home/dev1/moot-platform/PLAN.md` ni o'qi, birinchi bajarilmagan (`[ ]`) fazani aniqla va quyidagi tartibda bajar. Foydalanuvchi faza raqamini bergan bo'lsa (`/faza F3`), o'shani bajar.

## 1. Tayyorgarlik

- PLAN.md dagi faza vazifalarini va TZ dagi tegishli FR bo'limlarini o'qi
- Mavjud kodni ko'zdan kechir: qaysi app/model/service allaqachon bor — takrorlama
- Vazifalarni fayl to'qnashuvisiz guruhlarga bo'l: **bir app = bir agent**. Umumiy fayllar (settings, base.html, urls.py) faqat asosiy sessiyada tahrirlanadi

## 2. Bajarish (Workflow bilan parallel fan-out)

Foydalanuvchi ushbu loyihada ko'p parallel agent ishlatishga ruxsat bergan — Workflow tool bilan orkestrlash mumkin.

Model taqsimoti (agent opts.model):
- **asosiy model (omit)** — holat mashinalari, scoring/jarima/pairing/taqsimlash algoritmlari, service qatlami
- **opus** — xavfsizlikka tegishli kod (anonimlik, fayl himoya, permission) va yakuniy review
- **sonnet** — mexanik ish: CRUD viewlar, formalar, templatelar, admin ro'yxatlari, factory/test skeletlari

Har bir agentga prompt ichida ber: CLAUDE.md qoidalari (ayniqsa xavfsizlik invariantlari), tegishli TZ parchasi, aniq fayl ro'yxati, "faqat shu fayllarni yoz" cheklovi.

## 3. Integratsiya va tekshiruv

- Agentlar tugagach: importlar, URLlar, migratsiyalarni asosiy sessiyada bir-biriga ula
- `make check` ishlat — ruff + `makemigrations --check` + pytest yashil bo'lishi SHART
- Opus agent bilan adversarial review: "bu diffda anonimlik/permission/fayl xavfsizligi buzilgan joyni top"
- Topilgan muammolarni tuzat, `make check` qayta

## 4. Yakunlash

- PLAN.md da bajarilgan vazifalarni `[x]` qil
- Commit(lar): `F<N>: <tavsif>` + push (remote sozlangan bo'lsa)
- Harness task (TaskUpdate) statusini yangila
- Foydalanuvchiga o'zbek tilida qisqa hisobot: nima qilindi, qanday tekshirildi, keyingi faza nima
