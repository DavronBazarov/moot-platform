# International Digital Law Moot — loyiha qoidalari

TDYU "International Digital Law Moot" xalqaro tanlovining rasmiy platformasi.
Manba hujjatlar ustuvorligi: **Nizom > TZ (`/home/dev1/international_digital_law_moot_texnik_topshiriq (1).md`) > PLAN.md**.
Reja va progress: `PLAN.md` (100 vazifa, 12 faza) — vazifa bajarilganda checkboxni `[x]` qil.

## Qat'iy stack (o'zgartirilmaydi)

- Python 3.13 · Django 5.2 LTS (`Django>=5.2,<5.3`) · PostgreSQL 17 · psycopg3
- Frontend: **faqat** Django Templates + HTMX 2 + Tailwind CSS 4 CLI + vanilla JS. **React/Vue/SPA/DRF API TAQIQLANADI** (TZ §14.2, §26)
- Celery + Redis (fon vazifalari), ClamAV (fayl skan), WeasyPrint (PDF), private storage
- UI tili: **English**. Kod/kommentlar: English. Foydalanuvchi bilan muloqot: **O'zbek tilida**
- Dev: Docker Compose, LAN port **:8350**

## Arxitektura qoidalari (TZ §13)

- Modulli monolit, 16 app: accounts, competitions, institutions, teams, judges, content, cases, memorandums, written_evaluations, oral_rounds, appeals, results, certificates, notifications, audit, common
- Qatlamlar: views (HTTP) → services (biznes amallar) → selectors (murakkab o'qish) → models. **Biznes logika view yoki template ichida yozilmaydi**
- Barcha hisob-kitoblar serverda, `Decimal` bilan; frontenddan kelgan jami/reytingga ishonilmaydi (§10.18-19)
- PK: UUID. Sanalar: timezone-aware, default `Asia/Tashkent`. Ballar: `DecimalField`

## Xavfsizlik invariantlari (har o'zgarishda tekshir)

1. **Anonimlik**: hakam querylarida/templatelariada Team/Institution nomi hech qachon chiqmaydi — faqat shifr (`IDL-YYYY-XNNNN`). Hakamga beriladigan fayl nomi xavfsiz nomga almashtiriladi
2. **Fayllar**: hech qachon ochiq `/media/` URL yo'q — faqat permission-tekshiruvchi download view; ClamAV skandan o'tmagan fayl ko'rsatilmaydi
3. **Ruxsatlar**: har bir view server tomonda permission tekshiradi (common/permissions.py mixinlari); tugma yashirish himoya emas
4. Muhim amallar `audit.services.log_action` bilan yoziladi (FR-AUD-002 ro'yxati)
5. Submit qilingan baho hakam tomonidan o'zgartirilmaydi; faqat admin sabab bilan qayta ochadi

## Ish tartibi

- Fazalar PLAN.md tartibida, ketma-ket. Yangi faza = `/faza` skillini ishlat (parallel agentlar bilan Workflow)
- Model taqsimoti: murakkab logika/algoritmlar — asosiy model (Fable); xavfsizlik review — Opus agent; mexanik CRUD/template/test — Sonnet agentlar
- Har faza oxirida: `make check` (ruff + migratsiya tekshiruvi + pytest) yashil bo'lishi SHART, keyin commit + push
- Commit: `F<N>: <qisqa tavsif>` formatida, kichik mantiqiy commitlar
- Migratsiyalar har doim commitga kiradi; `makemigrations --check` toza bo'lishi kerak
- Test: pytest + pytest-django, factory-boy. Yangi service/algoritm = unit test majburiy

## Buyruqlar

- `make up` — dev muhitni ko'tarish (web :8350, mailpit UI :8351)
- `make check` — ruff + format + migration check + pytest (docker ichida)
- `make test` — faqat pytest
- `make sh` — web konteyner shell
