# International Digital Law Moot — loyiha qoidalari

TDYU "International Digital Law Moot" xalqaro tanlovining rasmiy platformasi.
Manba hujjatlar ustuvorligi: **Nizom > TZ (`/home/dev1/international_digital_law_moot_texnik_topshiriq (1).md`) > PLAN.md**.
Reja va progress: `PLAN.md` (112 vazifa, 13 faza) — vazifa bajarilganda checkboxni `[x]` qil.

## Qat'iy stack (o'zgartirilmaydi)

- Python 3.13 · Django 5.2 LTS (`Django>=5.2,<5.3`) · PostgreSQL 17 · psycopg3
- Frontend: **faqat** Django Templates + HTMX 2 + Tailwind CSS 4 CLI + vanilla JS. **React/Vue/SPA/DRF API TAQIQLANADI** (TZ §14.2, §26)
- Dizayn: butun ko'rinish **`static/src/input.css`** dagi komponent qatlamidan keladi.
  Shablon yozishdan oldin `docs/design-system.md` ni o'qi. Shablonda uzun utility
  zanjiri emas, ma'noli sinf yoziladi: `btn btn-primary`, `card`, `table`, `input`.
  Ikonka `{% icon %}` (Iconsax), nishon `{% badge_class %}`, input sinflari
  `apps/common/form_styles.py` dan. `slate-*`, `rounded-md`, `dark:` ishlatilmaydi.
- Celery + Redis (fon vazifalari), ClamAV (fayl skan), WeasyPrint (PDF), private storage
- UI **3 tilli**: `uz` (asosiy, prefikssiz `/`), `ru` (`/ru/`), `en` (`/en/`).
  Manba matnlar (msgid) **ingliz tilida** yoziladi, tarjimalar `locale/<til>/LC_MESSAGES/django.po` da.
  Kod/kommentlar: English. Foydalanuvchi bilan muloqot: **O'zbek tilida**
- Dev: Docker Compose, LAN port **:8350**

## Arxitektura qoidalari (TZ §13)

- Modulli monolit, 16 app: accounts, competitions, institutions, teams, judges, content, cases, memorandums, written_evaluations, oral_rounds, appeals, results, certificates, notifications, audit, common
- Qatlamlar: views (HTTP) → services (biznes amallar) → selectors (murakkab o'qish) → models. **Biznes logika view yoki template ichida yozilmaydi**
- Barcha hisob-kitoblar serverda, `Decimal` bilan; frontenddan kelgan jami/reytingga ishonilmaydi (§10.18-19)
- PK: UUID. Sanalar: timezone-aware, default `Asia/Tashkent`. Ballar: `DecimalField`

## Identifikator va xabar kanali

- **Foydalanuvchi identifikatori — email manzili** (TZ FR-AUTH-001, §12.1).
  `USERNAME_FIELD = "email"`, bazada DOIM butunlay kichik harfda — buni
  `User` dagi `user_email_is_lowercase` CheckConstraint kafolatlaydi.
  Nega muhim: `ModelBackend` `get_by_natural_key()` orqali AYNIQ moslikni
  qidiradi, ya'ni aralash registr saqlansa `Foo@x.com` bilan ro'yxatdan
  o'tgan odam `foo@x.com` yozib kira olmay qolardi.
- **Yagona normalizatsiya nuqtasi — `apps/common/email.py`**
  (`normalize_email`). Forma, menejer, django-axes hook'i va Google orqali
  kirish — hammasi aynan shu funksiyani chaqiradi. Boshqa joyda manzilni
  "qo'lda" tozalash TAQIQLANADI: bitta joy chetlab o'tsa kirish jimgina
  uzilib qoladi. Formada `NormalizedEmailField` ishlatiladi.
  Gmail nuqta/plus alias'lari ATAYLAB birlashtirilmaydi — universitet
  domenida `a.b@` va `ab@` ikki xil odam.
- **Har hodisa ikki kanaldan ketadi.** `notify_user()` BITTA chaqiruvda
  kabinet yozuvini ham, xatni ham yaratadi. Ular alohida funksiya bo'lsa,
  yangi hodisa yozgan odam ertami-kechmi birini unutadi va buni hech kim
  sezmaydi. `email=False` — faqat shovqinli hodisalar uchun, har ishlatilishi
  izoh bilan asoslanadi.
- **Pochta loyihadan BITTA eshik orqali chiqadi — `apps/notifications/email.py`.**
  `django.core.mail` ni boshqa joyda import qilish taqiqlanadi va buni
  regressiya testi qo'riqlaydi. Yuborish har doim fon vazifasi orqali
  (`send_email_task`), so'rov ichida emas.
- **`EmailLog` xat MATNINI saqlamaydi** va `body` ustuni umuman yo'q
  (TZ §21): tasdiqlash va parol tiklash xatlarida tirik token bo'ladi,
  jurnal esa `/management/emails/` da administratorga ochiq. Jurnalda faqat
  shablon nomi va maxfiy bo'lmagan kontekst; matn yuborish paytida qayta
  render qilinadi. Token `CONTEXT_BUILDERS` orqali o'sha payt yasaladi.
- **Xat qabul qiluvchining tilida** ketadi (`User.language`). "Yuborish
  paytidagi faol til" noto'g'ri bo'lardi: hodisalarning ko'pini administrator
  boshlaydi, ya'ni jamoa administratorning tilida xat olardi.
- Parolni tiklashning IKKI yo'li bor va ikkalasi ham kerak: foydalanuvchi
  o'zi (`/accounts/password/reset/`, FR-AUTH-003) va administrator
  (`/management/users/<pk>/reset-password/`) — ikkinchisi pochta qutisi
  o'lgan yoki xato yozilgan holatda yagona chiqish yo'li. Vaqtinchalik parol
  ekranda bir marta ko'rsatiladi va HECH QACHON xat bilan yuborilmaydi.
- **Chetlashishlar rasmiy qayd:** `docs/tz-chetlashish.md`. Autentifikatsiya,
  bildirishnoma yoki aloqa maydonlariga tegadigan har o'zgarishda uni yangila.

## Xavfsizlik invariantlari (har o'zgarishda tekshir)

1. **Anonimlik**: hakam querylarida/templatelariada Team/Institution nomi hech qachon chiqmaydi — faqat shifr (`IDL-YYYY-XNNNN`). Hakamga beriladigan fayl nomi xavfsiz nomga almashtiriladi
2. **Fayllar**: hech qachon ochiq `/media/` URL yo'q — faqat permission-tekshiruvchi download view; ClamAV skandan o'tmagan fayl ko'rsatilmaydi
3. **Ruxsatlar**: har bir view server tomonda permission tekshiradi (common/permissions.py mixinlari); tugma yashirish himoya emas
4. Muhim amallar `audit.services.log_action` bilan yoziladi (FR-AUD-002 ro'yxati)
5. Submit qilingan baho hakam tomonidan o'zgartirilmaydi; faqat admin sabab bilan qayta ochadi

## Ko'p tillilik (i18n) qoidalari

- Foydalanuvchiga ko'rinadigan **har qanday yangi matn** darhol o'raladi:
  shablonda `{% translate %}` / `{% blocktranslate %}`, Python'da `gettext_lazy as _`
  (model/forma) yoki `gettext as _` (view/service). O'ralmagan matn = xato.
- `blocktranslate` ichida filtr/`{% url %}` ishlamaydi — `with` orqali oldindan hisobla.
- JS ga matn `{% translate "..." as var %}` + `{{ var|escapejs }}` orqali uzatiladi
  (tarjimadagi apostrof satrni buzmasligi uchun).
- **Lug'at kalitlari hech qachon tarjima qilingan matn bo'lmasin** — lazy proxy'ning
  hash'i faol tilga qarab o'zgaradi va `KeyError` beradi. Kalit — barqaror kod,
  yorliq alohida lug'atda (namuna: `apps/oral_rounds/views.py` `EVAL_STATUS_*`).
- Shablondagi solishtirishlar ham kod bo'yicha: `{% if t.status == "submitted" %}`,
  tarjima qilinadigan yorliq bo'yicha emas.
- Oqim: `make messages` → `.po` ni tarjima qil → `make messages-check` → `make messages-compile`
  → `docker compose restart web`. `.mo` fayllar repoga kiradi (prod образда kompilyatsiya yo'q).
- `choices`/`verbose_name` tarjimasi migratsiya to'polon qilmasin deb
  `apps/common/management/commands/makemigrations.py` tarjimalarni o'chirib ishlaydi — o'chirma.
- Testlar `LANGUAGE_CODE = "en"` bilan ishlaydi (manba matnlar bo'yicha assert qiladi).
- **DB kontenti ham 3 tilli**: `title_uz`/`title_ru`/`title_en` ustunlari + o'qish
  uchun `title = TranslatedText("title")` deskriptori (`apps/common/i18n_fields.py`).
  Shablon o'zgarmaydi (`{{ news.title }}`), lekin `title` endi ustun EMAS —
  `filter(title=…)` va `NewsPost(title=…)` xato beradi. Qidiruv uchun
  `translated_search_fields("title")`. Fallback: faol til → uz → birinchi to'ldirilgan.
- Maydonni bo'luvchi migratsiya **qo'lda yoziladi** — `makemigrations` uni
  `RemoveField`+`AddField` deb ko'radi va butun matnni o'chiradi. Namuna:
  `apps/content/migrations/0003_translated_content_fields.py`.
- Admin yozgan uzun matn — markdown, `{{ value|markdown }}` bilan chiqariladi
  (`nh3` tozalaydi). `|safe` hech qachon ishlatilmaydi.

## Ish tartibi

- Fazalar PLAN.md tartibida, ketma-ket. Yangi faza = `/faza` skillini ishlat (parallel agentlar bilan Workflow)
- Model taqsimoti: murakkab logika/algoritmlar — asosiy model (Fable); xavfsizlik review — Opus agent; mexanik CRUD/template/test — Sonnet agentlar
- Har faza oxirida: `make check` (ruff + migratsiya tekshiruvi + pytest) yashil bo'lishi SHART, keyin commit + push
- Commit: `F<N>: <qisqa tavsif>` formatida, kichik mantiqiy commitlar
- Migratsiyalar har doim commitga kiradi; `makemigrations --check` toza bo'lishi kerak
- Test: pytest + pytest-django, factory-boy. Yangi service/algoritm = unit test majburiy

## Buyruqlar

- `make up` — dev muhitni ko'tarish (web :8350)
- `make check` — ruff + format + migration check + pytest (docker ichida)
- `make test` — faqat pytest
- `make sh` — web konteyner shell
