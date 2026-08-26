# International Digital Law Moot — amalga oshirish rejasi

## Kontekst

TDYU uchun "International Digital Law Moot" xalqaro tanlovining rasmiy elektron platformasi. Manba: `/home/dev1/international_digital_law_moot_texnik_topshiriq (1).md` (TZ v1.0, ~90 FR talab). Eski `moot-platform` papkasi o'chirilgan — noldan boshlanadi.

**Kelishilgan qarorlar:**
- Stack: TZ bo'yicha qat'iy — Python 3.13, Django 5.2 LTS, PostgreSQL 17, Redis+Celery, HTMX 2 + Tailwind 4 CLI (SPA YO'Q), ClamAV, WeasyPrint, private storage
- Papka: `/home/dev1/moot-platform`
- Git: **GitHub private repo** boshidanoq (gh CLI)
- Dev port: **:8350** (bo'sh tekshirildi), LAN-only Docker Compose
- Arxitektura: modulli Django monolit, 16 app, service/selector qatlamlari (TZ §13)

## Agent va model strategiyasi

| Ish turi | Bajaruvchi |
|---|---|
| Arxitektura, holat mashinalari, scoring/jarima/pairing/taqsimlash algoritmlari | **Fable 5** (asosiy sessiya) |
| Xavfsizlik: anonimlik, fayl himoyasi, permission audit, security review | **Opus** subagentlar |
| CRUD viewlar, formalar, templatelar, admin ro'yxatlari, mexanik testlar | **Sonnet** parallel subagentlar |

Har faza Workflow orqali bajariladi: mustaqil vazifalar parallel fan-out (bir app = bir agent, fayl to'qnashuvisiz), faza oxirida barrier → migratsiya tekshiruvi + pytest + adversarial code-review (Opus verify). Fazalar ketma-ket — shoshilmasdan, har faza tasdiqlangach keyingisiga o'tiladi.

## Vazifalar (112 ta, 13 faza)

### F0 — Poydevor (1–8) [ketma-ket, keyin 5–8 parallel]
- [ ] **1.** GitHub private repo `moot-platform` + lokal klon `/home/dev1/moot-platform`
- [x] **2.** Django 5.2 skeleti: `config/settings/{base,local,test,production}.py`, `.env.example`, psycopg3
- [x] **3.** Dev Docker Compose: web, postgres:17, redis, celery worker/beat, clamav, mailpit (dev SMTP)
- [x] **4.** Custom `User` (UUID PK, email login, role) + birinchi migratsiya
- [x] **5.** 16 app skeleti: accounts, competitions, institutions, teams, judges, content, cases, memorandums, written_evaluations, oral_rounds, appeals, results, certificates, notifications, audit, common
- [x] **6.** Tailwind 4 CLI + HTMX 2 + `base.html` layout (nav, flash, forma xato uslubi — English UI)
- [x] **7.** Ruff + pre-commit + pytest-django + GitHub Actions CI (lint, test, migration check, tailwind build, collectstatic)
- [x] **8.** `role_required` permission mixinlari + `AuditLog` modeli va yozish servisi (FR-AUD-001)

### F1 — Auth va mavsumlar (9–16) [9–13 ∥ 14–16]
- [x] **9.** Email+parol login/logout, xavfsiz session cookie (FR-AUTH-001,004)
- [x] **10.** Email tasdiqlash havolasi (FR-AUTH-002)
- [x] **11.** Parol tiklash oqimi, bir martalik token (FR-AUTH-003)
- [x] **12.** django-axes + rate limiting: login/reset/registration (FR-AUTH-006, §18.7)
- [x] **13.** Foydalanuvchini bloklash (admin/superadmin) (FR-AUTH-005)
- [x] **14.** `Season` modeli + 8 holat + `is_current` (FR-SEA-001,002)
- [x] **15.** `SeasonDeadline` + `SeasonScoringConfig` + management CRUD (FR-SEA-003)
- [x] **16.** Timezone-aware sanalar, `Asia/Tashkent` default, lokal ko'rsatish (FR-SEA-004)

### F2 — Ochiq portal (17–24) [hammasi parallel]
- [x] **17.** Bosh sahifa: mavsum holati, muddatlar, yangiliklar, CTA (FR-PUB-001)
- [x] **18.** `OfficialDocument` + ochiq hujjatlar sahifasi (FR-PUB-002)
- [x] **19.** `NewsPost` CRUD + rejalashtirilgan e'lon (Celery beat) (FR-PUB-003)
- [x] **20.** `MediaItem` galereya (foto/video/translyatsiya) (FR-PUB-004)
- [x] **21.** `Sponsor` boshqaruvi + ko'rsatish tartibi (FR-PUB-005)
- [x] **22.** `Opportunity` axborot sahifasi (FR-PUB-006)
- [x] **23.** Statik sahifalar: About, Rules, Calendar, Contact
- [x] **24.** `/management/` panel skeleti: dashboard, navigatsiya, jadval komponenti (qidiruv/filter/pagination)

### F3 — Jamoa registratsiyasi (25–33)
- [x] **25.** `Institution` + normalized_name + admin merge (§12.3)
- [x] **26.** `Team`+`TeamMember`+`Coach` modellari, unique cheklovlar (FR-TEAM-001..004)
- [x] **27.** Ko'p bosqichli ariza formasi (Draft) + hujjat yuklash
- [x] **28.** Ariza holat mashinasi: Draft→Submitted→Under Review→... (FR-TEAM-007)
- [x] **29.** Bir talaba–bir jamoa, bir OTM–bir jamoa (`max_teams_per_university`) validatsiya (FR-TEAM-005,006)
- [x] **30.** Admin ko'rib chiqish: Approve/Reject/Needs Correction + izoh (FR-TEAM-008)
- [x] **31.** Anonim shifr generatori `IDL-YYYY-XNNNN` — unique, audit bilan (FR-TEAM-010)
- [x] **32.** `TeamChangeRequest` oqimi (tasdiqdan keyingi o'zgarishlar) (FR-TEAM-009)
- [x] **33.** Jamoa kabineti dashboard (`/team/`)

### F4 — Hakam registratsiyasi (34–39) [F3 bilan qisman parallel]
- [x] **34.** `JudgeProfile`+`Expertise`+`Document`+`Availability` modellari (FR-JUD-001)
- [x] **35.** Hakam ariza formasi + holatlar (FR-JUD-002)
- [x] **36.** Admin tasdiqlash + yuklama limitlari (max ish/raund) (FR-JUD-003)
- [x] **37.** `ConflictDeclaration` + raqamli tasdiqlash UI (FR-JUD-004)
- [x] **38.** Hakam kabineti dashboard (`/judge/`)
- [x] **39.** Ariza holatlari bo'yicha email xabarnomalar (jamoa+hakam)

### F5 — Fabula va izohlar (40–45)
- [x] **40.** `CaseFile` versiyalar + e'lon + yakuniy versiya (FR-CLA-001,005)
- [x] **41.** `ClarificationQuestion` yuborish + holatlar + maxfiylik (FR-CLA-002,003)
- [x] **42.** `Clarification`+`Batch` — barcha jamoalarga **bir vaqtda** e'lon (FR-CLA-004)
- [x] **43.** Ochiq Case/Clarifications sahifalari
- [x] **44.** Jamoa kabinetida savollar tarixi
- [x] **45.** Yangi hujjat/izoh e'loni emaillari

### F6 — Memorandum va fayl xavfsizligi (46–55) [46 birinchi, qolgani parallel]
- [x] **46.** Private storage + permission-tekshiruvchi download view (hech qachon ochiq `/media/`) (§14.4, §18.4)
- [x] **47.** `Memorandum`+`MemorandumVersion` modellari, unique `season+team+side` (§12.8)
- [x] **48.** Yuklash UI: PDF+DOCX, progress, versiyalash, faol versiya (FR-MEM-002,003)
- [x] **49.** ClamAV skan Celery task + `malware_scan_status` oqimi
- [x] **50.** Fayl nomi + PDF/DOCX metadata anonimlik tekshiruvi (pypdf/python-docx) (FR-MEM-005)
- [x] **51.** `AIDeclaration` forma (FR-MEM-006)
- [x] **52.** Topshirish tasdig'i: raqam, vaqt, email (FR-MEM-004,007)
- [x] **53.** Kechikish jarimasi servisi — TZ formulasi, mavsum sozlamasidan (BR-PEN-001..004)
- [x] **54.** 24 soat qoidasi: bloklash + `Written Stage Disqualified` + admin istisno (FR-MEM-008)
- [x] **55.** Umumiy nosozlik rejimi: ommaviy deadline uzaytirish + audit + e'lon (FR-MEM-009)

### F7 — Taqsimlash va yozma baholash (56–63)
- [x] **56.** `WrittenAssignment` + "Assign judges" algoritmi: 2 hakam, yuklama, conflict, teng taqsimot (FR-ASG-001,002)
- [x] **57.** Qo'lda qayta biriktirish + audit (FR-ASG-003)
- [x] **58.** Hakam baholash varaqasi: anonim ko'rinish, 5 mezon (jami 30), 0.5 qadam validatsiya (FR-WEV-001..003)
- [x] **59.** Draft/Submit + admin qayta ochish (FR-WEV-004)
- [x] **60.** Ikki hakam o'rtachasi + jarima ayirish, `max(0, ...)` (FR-WEV-005,006)
- [x] **61.** Hakam deadline eslatmalari + admin ogohlantirish (FR-ASG-004)
- [x] **62.** Admin baholash monitoringi (kim topshirdi/topshirmadi)
- [x] **63.** "Anonimlik buzilgan" flag oqimi (hakam→admin)

### F8 — Og'zaki raundlar va taymer (64–73)
- [x] **64.** `RoundStage`+`Venue`+`OralRound`+`RoundJudge` modellari (§12.10)
- [x] **65.** Saralash random pairing: OTM ajratish, rol balansi, takror oldini olish (FR-RND-002)
- [x] **66.** Pley-off bracket: seed/reyting/qur'a — mavsum sozlamasi (FR-RND-003)
- [x] **67.** Jadval boshqaruvi + meeting URL + jamoa/hakam ko'rinishi (FR-RND-004,005)
- [x] **68.** Raundga toq sonli hakam biriktirish (3/5) (FR-RND-006)
- [x] **69.** `TimerSession` — server-side hisob: start/pause/resume/finish, reload'da tiklanish (FR-TIM-001..003)
- [x] **70.** Taymer operator sahifasi: cheklangan muddatli token havola, faqat taymer (§6.6)
- [x] **71.** `OralEvaluation` varaqasi: 5 mezon × 15 = 75 (FR-OEV-001)
- [x] **72.** `SpeakerEvaluation` — best speaker ma'lumotlari (FR-OEV-002)
- [x] **73.** Raund natijasi: hakamlar o'rtachasi + g'olibni admin tasdiqlaydi (FR-OEV-003,004)

### F9 — E'tiroz, natijalar, sertifikatlar (74–83)
- [x] **74.** `Appeal`+`AppealEvidence`+`Penalty` modellari (§12.11)
- [x] **75.** E'tiroz formasi + "hakam bahosiga e'tiroz yo'q" ogohlantirishi (FR-APL-001,002)
- [x] **76.** Admin e'tiroz qarori + chora/jarima + email (FR-APL-003..005)
- [x] **77.** `TeamSeasonResult` + 30/70 hisoblash servisi (Decimal, normalizatsiya) (FR-RES-001..004)
- [x] **78.** Tie-break zanjiri — sozlanadigan ketma-ketlik (FR-RES-005)
- [x] **79.** Natija workflow: Calculated→Under Review→Approved→Published (FR-RES-006)
- [x] **80.** Ochiq natijalar sahifasi + `Award` nominatsiyalari (FR-RES-007)
- [x] **81.** `CertificateTemplate` + WeasyPrint PDF + QR + serial raqam (FR-CER-001..003)
- [x] **82.** Ochiq sertifikat tekshirish sahifasi (raqam/QR) (FR-CER-004)
- [x] **83.** Sertifikat bekor qilish + qayta generatsiya, `revoked` holat (FR-CER-005)

### F10 — Bildirishnoma, audit, hisobotlar (84–90)
- [x] **84.** `Notification` + kabinet ichki ro'yxati (unread/read) (FR-NOT-002)
- [x] **85.** `EmailLog` + barcha email triggerlarini yagona notification servisiga yig'ish (FR-NOT-001, Celery)
- [x] **86.** Deadline eslatmalari — Celery beat rejalashtirilgan tasklar (§22)
- [x] **87.** Barcha majburiy audit amallarini `AuditLog`ga ulash + o'zgarmaslik (FR-AUD-002,003)
- [x] **88.** Admin hisobotlar: ekran jadvali + XLSX eksport (openpyxl) (§23)
- [x] **89.** Mavsumlararo statistika sahifasi
- [x] **90.** Mavsum arxivlash — read-only rejim (§19)

### F11 — Sifat, xavfsizlik, production (91–100)
- [x] **91.** Unit testlar: shifr, jarima formulasi, o'rtachalar, 30/70, tie-break, sertifikat raqami (§24.1)
- [x] **92.** Permission testlari — 9 ta majburiy holat (§24.3)
- [x] **93.** Biznes testlari — 9 ta qoida (§24.4)
- [x] **94.** Integration + to'liq E2E senariy testi (§24.2, §24.5)
- [x] **95.** **Xavfsizlik auditi (Opus panel)**: anonimlik leak, fayl himoyasi, XSS/CSRF/IDOR, permission bypass
- [x] **96.** CSP + security headers + HTTPS konfiguratsiya + rate limiting yakuniy tekshiruv (§18)
- [x] **97.** Production compose: Nginx+Gunicorn+backup skriptlari (kunlik pg_dump, 30 kun) (§20)
- [x] **98.** Monitoring: loglar, healthcheck, disk/SSL kuzatuvi (Sentry ixtiyoriy) (§21)
- [x] **99.** LAN deploy `:8350` + seed data + demo mavsum
- [x] **100.** Hujjatlar: README, deploy/backup yo'riqnoma, admin/hakam/jamoa qo'llanmalari + 25 ta qabul mezoni checklist (§25, §30)

### F12 — Email → telefon: identifikator almashtirish (101–112) — BAJARILGAN, KEYIN QAYTARILGAN

Buyurtmachi qarori bilan email loyihadan butunlay olib tashlangan edi. **2026-08-26 da
bu qaror bekor qilindi** — F13 ga qarang. Bandlar tarixiy yozuv sifatida qoladi:
ular bajarilgan, keyin teskariga o'girilgan.

- [x] **101–112.** Telefon identifikatori, `apps/common/phone.py`, email
  infratuzilmasini olib tashlash, aloqa maydonlari, seed va testlar, hujjatlar.
  Tafsilot: `git log --oneline f9c4b29` va o'sha davrdagi `docs/tz-chetlashish.md`.

### F13 — Telefon → email: TZ ga qaytish + Google Sign-In (113–124)

**Nega.** Telefon TZ dan chetlashish edi va loyihaning o'z hujjati uni «Yuqori»
xavf deb qayd qilgan: `+998` majburiyligi **chet ellik ishtirokchini mustaqil
ro'yxatdan o'tishdan to'sardi**, holbuki tanlov xalqaro. Ikkinchi sabab —
tashqi xabar kanali umuman yo'q edi: foydalanuvchi saytga kirmasa, deadline
haqida ham, arizasi tasdiqlangani haqida ham hech narsa bilmasdi.

Bu faza TZ ning FR-AUTH-001/002/003, FR-NOT-001 va §12.1/§12.4 bandlarini
tiklaydi. Google Sign-In esa TZ da yo'q — u yangi chetlashish
(`docs/tz-chetlashish.md`).

**Faza A — identifikator (bajarildi)**

- [x] **113.** `apps/common/email.py` — yagona normalizatsiya nuqtasi + `NormalizedEmailField`
- [x] **114.** `User.email` (`USERNAME_FIELD`, unique, kichik harf `CheckConstraint`), `email_verified_at`, `language`, `google_sub` + qo'lda yozilgan migratsiya
- [x] **115.** `Team.contact_email`, `TeamMember.email`, `Coach.email` qaytdi; `SiteSetting.contact_phone` o'chdi; FR-TEAM-005 email bo'yicha (`Lower()`)
- [x] **116.** Telefon infratuzilmasi butunlay o'chdi (`phone.py`, `UzPhoneField`, JS maska, CSS, filtr, ikonka, 2 test moduli)
- [x] **117.** Seed `@demo.moot.invalid` domeniga o'tdi, `--admin-email` flaglari; testlar `@example.test` ga
- [x] **118.** Anonimlik skani kengaytirildi: email lokal qismi va domeni PDF metama'lumotida familiya **va** OTM ni oshkor qiladi
- [x] **119.** uz/ru tarjimalari

**Faza B — pochta infratuzilmasi**

- [ ] **120.** `EMAIL_*` sozlamalari, mailpit (dev), `EmailLog` (`body` ustunisiz), `apps/notifications/email.py` — pochta chiqadigan yagona eshik
- [ ] **121.** `send_email_task` + `requeue_stale_emails` / `alert_failed_emails` / `purge_email_logs`; `notify_user` bitta chaqiruvda ikki kanal
- [x] **122.** Email tasdiqlash (FR-AUTH-002) va o'z-o'zidan parol tiklash (FR-AUTH-003); `/management/emails/` jurnali
- [x] **123.** `RateLimitMiddleware` til prefiksida ishlamayotgani tuzatildi + yangi cheklovlar

**Faza C — Google Sign-In**

- [ ] **124.** Standart kutubxona bilan OAuth 2.0 (yangi paketsiz); faqat MAVJUD hisobga kirish, hisob ochmaydi

## Verifikatsiya

- Har faza oxirida: `pytest` + `makemigrations --check` + Opus code-review (adversarial verify)
- F11 yakunida TZ §24.5 E2E senariysi jonli muhitda qo'lda o'tkaziladi: mavsum→registratsiya→shifr→fabula→memorandum→taqsimot→baholash→raundlar→natija→sertifikat
- Qabul: TZ §25 dagi 25 mezon bo'yicha checklist + 26-band (administrator parol tiklashi). 21-mezon boshqacha tekshiriladi — `docs/tz-chetlashish.md` §7

## MVP'dan keyinga qoldirilgan

Platformani jonli yurib chiqishda topilgan, lekin ishga tushishga to'sqinlik
qilmaydigan narsalar. Har biri buyurtmachi bilan kelishilgan holda keyinga
surildi — ro'yxat unutilmasligi uchun shu yerda.

- [ ] **B1.** Hakam kabinetida bandlik jadvali, mutaxassislik va hujjat
      qatorlarini **tahrirlab bo'lmaydi** — faqat qo'shish va o'chirish.
      O'chirib qayta qo'shish teng natija beradi (bu qatorlarga hech narsa
      bog'lanmagan), shuning uchun to'siq emas. Uchchala bo'limga birdan
      `UpdateView` qo'shilsin, aks holda interfeys nomuvofiq bo'ladi.
- [ ] **B2.** Kabinetlardagi "bajarilishi kerak" ro'yxatlari serverdagi
      tekshiruvdan ko'ra ko'proq narsa talab qiladi: jamoada 5 band ko'rinadi,
      `submit_team` 4 tasini tekshiradi; hakamda 4 band ko'rinadi,
      `submit_application` bittasini. Ro'yxat eslatma sifatida ishlaydi, lekin
      ikkisi bir xil gapirishi kerak. To'liq ro'yxat:
      `docs/rollar-boyicha-sinov.md` — Ilova B.
- [ ] **B3.** Ikki hakamning yozma ballari keskin farq qilsa hech kim
      ogohlantirilmaydi — `memorandum_written_score()` shunchaki o'rtachasini
      oladi. Aynan shu farq kelishuvning eng aniq izi (28 va 17 — o'rtacha
      22.5, hech kim sezmaydi). Tashkilotchiga signal kerak. Ochiq savollar:
      necha ball farq shubhali hisoblansin va signal qayerda ko'rinsin.
- [ ] **B4.** To'qnashuv deklaratsiyasi **ixtiyoriy**: `submit_application`
      faqat hujjat talab qiladi, `approve_judge` esa hech narsa. Natijada
      deklaratsiya bermagan hakamda "to'qnashuv yo'q" bilan "e'lon qilmagan"
      bir xil ko'rinadi — hujjat esa aynan shu farq uchun kerak. Tasdiqlashdan
      oldin kamida bitta deklaratsiya (hatto "Butun mavsum — to'qnashuv yo'q")
      talab qilinsin.
- [ ] **B5.** To'qnashuvlar tufayli hakam yetmasa administrator tiqilib
      qoladi. Og'zaki raundda faqat avtomatik biriktirish
      (`round-assign-judges`) va **o'chirish** (`round-judge-remove`) bor,
      **qo'lda qo'shish yo'q**. `Only N eligible judges found, M required`
      xatosidan chiqishning yagona yo'li — deklaratsiyani o'chirish, ya'ni
      himoya qilmoqchi bo'lgan hujjatni yo'q qilish. Sababi yozib qoldiriladigan
      qo'lda biriktirish kerak.
- [ ] **B6.** Hakam "hujjat jamoani oshkor qiladi" belgisini qo'ysa, u
      `anonymity_violation_flag` maydoniga va audit jurnaliga yoziladi —
      **boshqa hech qayerga**. `/management/written-evaluations/` panelida
      ko'rinmaydi, hech kimga xabar ketmaydi, baholash to'xtamaydi. Belgini
      faqat `/django-admin/` dan filtr bilan topish mumkin. Anonimlik
      buzilgani haqidagi eng ishonchli signal — hakamning o'zi aytgani —
      hozir e'tibordan chetda qolib ketadi. Panelga ro'yxat va tashkilotchiga
      xabar kerak.

## Eslatmalar

- TZ §26 dagi "MVP emas" ro'yxatiga kirmaymiz (SPA, WebSocket, chat, to'lov, SMS...). SMS qamrovdan tashqarida bo'lgani uchun telefon raqami TASDIQLANMAYDI — u faqat identifikator (`docs/tz-chetlashish.md` §4.2)
- Nizom ustuvorligi: TZ ziddiyatida Nizom qoidasi olinadi
- Har fazadan keyin GitHub'ga push + qisqa hisobot; xohlasangiz fazalararo pauza qilamiz ("shoshmasdan")
