# Texnik topshiriqdan chetlashishlar

**Hujjat maqomi:** rasmiy qayd. Buyurtmachi bilan kelishilishi kerak.
**Sana:** 2026-08-26 · **Qamrov:** autentifikatsiya, bildirishnomalar, aloqa maydonlari
**Manba hujjat:** `international_digital_law_moot_texnik_topshiriq (1).md` (bundan keyin — **TZ**)

---

## 1. Nima uchun bu hujjat kerak

Ishlab chiqilgan tizim TZ dan bir necha joyda farq qiladi. Farqlar kodda
izohlar bilan tushuntirilgan, lekin **buyurtmachi kod o'qimaydi** — shuning
uchun har bir chetlashish shu yerda, bitta joyda qayd qilinadi.

Hujjat har bir chetlashish uchun to'rt savolga javob beradi:
**nima o'zgardi · TZ da nima yozilgan · o'rniga nima qilindi · qanday xavf
qabul qilindi.**

---

## 2. 2026-08 dagi «email → telefon» qarori BEKOR QILINDI

Bu hujjatning avvalgi tahriri butunlay boshqa narsa haqida edi: 2026-08-20 da
buyurtmachi qarori bilan **email loyihadan butunlay olib tashlangan**,
identifikator telefon raqamiga almashtirilgan edi. Ro'yxatdan o'tishni
soddalashtirish va SMTP relayga bog'liqlikdan qochish ko'zda tutilgandi.

**2026-08-26 da bu qaror qaytarildi.** Ikki sabab:

1. **Chet ellik ishtirokchi mustaqil ro'yxatdan o'ta olmasdi.** Tizim faqat
   `+998` bilan boshlanadigan raqamlarni qabul qilardi, musobaqa esa xalqaro
   va demo ma'lumotda allaqachon qozoq, qirg'iz va tojik universitetlari bor.
   Bu xavf o'sha tahrirning o'zida **«Yuqori»** deb baholangan va §10 da ochiq
   yozilgan edi: *«birinchi xalqaro mavsumdan oldin yopilishi kerak bo'lgan
   band»*. Endi u yopildi.
2. **Tashqi xabar kanali yo'q edi.** Yagona kanal — kabinet ichidagi
   bildirishnoma. Foydalanuvchi saytga kirmasa, deadline haqida ham, arizasi
   tasdiqlangani haqida ham hech narsa bilmasdi.

Natijada tizim TZ ga **yaqinlashdi**: FR-AUTH-001, FR-AUTH-002, FR-AUTH-003,
FR-NOT-001 va §12.1/§12.4 bandlari tiklandi.

> Eski hujjatning to'liq matni git tarixida:
> `git show f9c4b29:docs/tz-chetlashish.md`

---

## 3. Amaldagi chetlashishlar — umumiy jadval

| # | TZ bandi | Asl talab | Bizdagi yechim | Turi |
|---|---|---|---|---|
| 1 | **FR-NOT-001** | 14 hodisada email | Hammasi ikki kanaldan ketadi (kabinet + xat). Uch hodisa ataylab faqat kabinetda: takroriy deadline eslatmasi, administratorlarga yig'ma digest, pochta nosozligi haqidagi ogohlantirish | Qisman |
| 2 | **FR-JUD-001, §12.1** | ariza maydonlari orasida **telefon** | Telefon raqami loyihada **umuman saqlanmaydi** | O'chirildi |
| 3 | **§12.6** `Certificate.recipient_email` | qabul qiluvchining emaili | `recipient_reference` — sertifikat kabinetdan beriladi, xat bilan emas | Almashtirildi |
| 4 | **FR-AUTH-003** | foydalanuvchi email orqali tiklaydi | Foydalanuvchi **ham** tiklaydi, administrator **ham** tiklay oladi | Kengaytirildi (chetlashish emas) |
| 5 | **FR-AUTH-002** | manzil havola orqali tasdiqlanadi | Havola bor; qo'shimcha ravishda administrator manzilni sabab bilan "tasdiqlangan" deb belgilay oladi (`/management/users/<pk>/verify-email/`), **faqat bir tomonlama** | Kengaytirildi (chetlashish emas) |
| 6 | — (TZ da yo'q) | — | **Google Sign-In** qo'shildi | Qo'shildi |

**4 va 5-bandlarning sababi bitta:** pochta qutisi o'lgan yoki ro'yxatdan
o'tishda xato yozilgan bo'lsa, tokenli havola HECH QACHON yetib bormaydi va
qayta yuborish ham yordam bermaydi. Bu nosozlik turini aynan email keltirib
chiqardi — telefon davrida u yo'q edi. Shuning uchun ikkala amal ham
saqlanadi, ikkalasi ham majburiy sabab talab qiladi va auditga yoziladi.
"Tasdiqni bekor qilish" tugmasi ATAYLAB yo'q: u ariza topshirishni jimgina
to'sib qo'yardi va ekranda hech qanday sabab ko'rinmasdi.

**O'zgarmagan bandlar:** FR-AUTH-001, FR-AUTH-004, FR-AUTH-005,
FR-AUTH-006, FR-NOT-002, FR-NOT-003, FR-TEAM-005, FR-AUD-*.

---

## 4. Google Sign-In — TZ da yo'q, qo'shildi

**TZ nima deydi.** §32 dagi yakuniy qarorlar jadvalida faqat
`Login | Email + password, Django session`. OAuth, SSO yoki «Sign in with»
TZ da umuman uchramaydi.

**Nima qo'shildi.** Kirish sahifasida «Google bilan kirish» tugmasi.

**Eng muhim cheklov:** Google orqali kirish **FAQAT MAVJUD hisobga** ishlaydi.
U hech qachon yangi hisob ochmaydi va rol so'ramaydi. Sabab: rolni
(jamoa vakili / hakam / administrator) faqat tashkilotchi bera oladi, OAuth
provayderi emas. Noma'lum manzil bilan kelgan odamga «avval odatdagi tartibda
ro'yxatdan o'ting» deyiladi.

**Qabul qilingan xavflar.**

| Xavf | Chora |
|---|---|
| Provayderga bog'liqlik: Google yotsa yoki hisobni bloklasa, kirish yo'li yo'qoladi | Parol bilan kirish HAR DOIM ishlaydi va u asosiy yo'l bo'lib qoladi. Google — qo'shimcha qulaylik, yagona yo'l emas |
| Google Workspace manzilini domen administratori boshqa odamga bera oladi; bizning auditoriya esa aynan universitet pochtalari — qayta berilgan manzil parolsiz hisob egallashga olib kelardi | Birinchi kirishda Google'ning barqaror `sub` identifikatori `User.google_sub` ga yoziladi. Keyingi kirishda `sub` mos kelmasa — rad etiladi va auditga yoziladi |
| Bloklangan hisob Google orqali kirib ketishi | `django.contrib.auth.login()` `is_active` ni TEKSHIRMAYDI (u tekshiruv `ModelBackend` ichida, biz esa `authenticate()` ni chaqirmaymiz). Shuning uchun aniq tekshiruv qo'yilgan va test bilan qulflangan |
| Token oshkor bo'lishi | `access_token`, `id_token`, `refresh_token`, `code`, `state` va to'liq `sub` **hech qachon** logga ham, auditga ham yozilmaydi (TZ §21). Buni test tekshiradi |
| Yangi paketga bog'liqlik | Kutubxona qo'shilmadi: oqim standart kutubxona bilan yozilgan (`secrets`, `urllib.request`, `json`). Loyihaning third-party ro'yxati `["axes"]` bo'lib qoladi |

---

## 5. Ma'lumotlar modeli — TZ ga qaytarilgan maydonlar

| Model / maydon | Holat |
|---|---|
| `User.email` | **Qaytdi** — `USERNAME_FIELD`, noyob, bazada doim kichik harfda |
| `User.email_verified_at` | **Qaytdi** — FR-AUTH-002 |
| `User.language` | **Yangi** — xat qabul qiluvchining tilida ketishi uchun (TZ da yo'q, lekin FR-NOT-001 ni to'g'ri bajarish uchun kerak) |
| `User.google_sub` | **Yangi** — 4-bandga qarang |
| `User.phone` | **O'chdi** |
| `Team.contact_email` | **Qaytdi** (§12.4). Ixtiyoriy: vakilning `User.email` i baribir majburiy va noyob |
| `TeamMember.email` | **Qaytdi** (§12.4). Majburiy — FR-TEAM-005 kaliti |
| `Coach.email` | **Qaytdi** (§12.4). Ixtiyoriy |
| `SiteSetting.contact_phone` | **O'chdi** — saytda telefon umuman qolmadi |
| `EmailLog` | **Qaytdi** (§12.13), lekin `body` ustunisiz — 7-bandga qarang |
| `Certificate.recipient_email` | Tiklanmadi — `recipient_reference` qoladi (3-jadvaldagi 3-band) |

---

## 6. Email normalizatsiyasi va ATAYLAB qabul qilinmagan qoidalar

Manzil bazada **butunlay kichik harfda** saqlanadi va buni DB darajasidagi
`user_email_is_lowercase` cheklovi kafolatlaydi. Yagona normalizatsiya nuqtasi —
`apps/common/email.py`.

**Nega local-part ham kichik harfga keltiriladi.** RFC 5321 bo'yicha `@` dan
chapdagi qism rasman registrga sezgir. Lekin amalda hech bir yirik provayder
ularni ajratmaydi, Google OAuth manzilni kichik harfda qaytaradi, va eng
muhimi — `ModelBackend.authenticate()` `get_by_natural_key()` orqali **ayniq
moslikni** qidiradi. Aralash registr saqlansa, `Foo@x.com` bilan ro'yxatdan
o'tgan odam `foo@x.com` yozib kira olmay qolardi va sababi hech qayerda
ko'rinmasdi. **Bu — TZ dan emas, RFC dan chetlashish** va u ataylab qabul
qilingan.

**Gmail nuqta/plus alias'lari QAMROVDAN TASHQARIDA.** `a.b@` va `ab@` bir xil
deb hisoblanmaydi, `alice+moot@` ham kesilmaydi. Uch sabab:

1. Nuqtani e'tiborsiz qoldirish — faqat Gmail qoidasi. Universitet domenida
   `a.b@tsul.uz` va `ab@tsul.uz` **ikki xil odam**, ularni birlashtirish
   begona talabani jimgina rad etardi.
2. Plus-address ba'zi provayderlarda alohida pochta qutisi — kesish begona
   odamning manzilini yasagan bo'lardi.
3. Xato xabarida odam yozmagan manzil ko'rinib qolardi.

**FR-TEAM-005 uchun bu nimani anglatadi.** «Bir talaba — bir jamoada» qoidasi
`TeamMember.email` bo'yicha, `Lower()` bilan tekshiriladi. Ya'ni bitta odam
`a.b@tsul.uz` va `ab@tsul.uz` bilan ikki jamoaga yozila oladi. Buni TZ ning
o'zi ko'zda tutgan qo'shimcha choralar qoplaydi: **talaba hujjati**
(`student_document`) va **administrator moderatsiyasi** — FR-TEAM-005 aynan
shu uchtasini birga sanaydi.

---

## 7. Anonimlik: email familiyani VA universitetni oshkor qiladi

Bu — email qaytishi bilan paydo bo'lgan **yangi** xavf, telefonda umuman
yo'q edi.

`apps/memorandums/tasks.py` yuklangan PDF/DOCX ning metama'lumotini skanlaydi
va unda jamoa nomi, OTM nomi yoki a'zolarning ismi bo'lsa hujjatni belgilaydi
(CLAUDE.md, 1-invariant: hakam jamoani tanimasligi kerak).

`/Author` maydonidagi telefon raqami hech narsani oshkor qilmasdi.
`ivanov.a@tsul.uz` esa **ikkitasini** beradi:

- **familiyani** — ism-skani ushlamaydigan ko'rinishda (bosh harflar,
  qisqartma, transliteratsiya);
- **universitetni** — domen orqali. `tsul` esa «Tashkent State University of
  Law» ichida so'z sifatida **yo'q**, ya'ni mavjud OTM-nomi skani uni hech
  qachon ushlamasdi.

Shuning uchun skan kengaytirildi: a'zoning manzili va jamoaning aloqa manzili
lokal qismga (`[._+-]` bo'yicha) va domen yorliqlariga bo'linadi; 3 belgidan
uzunlari taqiqlangan so'zlar ro'yxatiga qo'shiladi. Ommaviy pochta domenlari
(`gmail`, `yandex`, `mail`, …) hisobga olinmaydi — ular hech kimni
tanitmaydi va har hujjatda soxta ogohlantirish berardi.

---

## 8. Chiquvchi pochta: nima saqlanadi va nima saqlanmaydi

`EmailLog` TZ §12.13 dagi maydonlar bilan qaytdi, **bitta farq bilan**:
`body` ustuni yo'q va bo'lmaydi ham.

**Sabab.** Tasdiqlash va parol tiklash xatlarida **tirik token** bo'ladi,
jurnal esa `/management/emails/` da har qanday administratorga ochiq. TZ §21
loglarda token saqlashni taqiqlaydi. Shuning uchun jurnalda faqat shablon
nomi va maxfiy bo'lmagan kontekst turadi; matn **yuborish paytida** qayta
render qilinadi va token o'sha payt yasaladi — na bazaga, na broker
payload'iga tushadi. TZ ning o'z maydonlar ro'yxatida ham `body` yo'q.

Pochta loyihadan **bitta eshik** orqali chiqadi
(`apps/notifications/email.py`) va buni regressiya testi qo'riqlaydi: boshqa
joyda `django.core.mail` ishlatilsa, o'sha xat jurnalni ham, qayta urinish
siyosatini ham, qabul qiluvchining tilini ham chetlab o'tardi — yuborilardi,
lekin hech qayerda qayd bo'lmasdi.

---

## 9. Qabul qilingan xavflar — yig'ma ro'yxat

| # | Xavf | Ta'sir | Yumshatish |
|---|---|---|---|
| 1 | SMTP relayga bog'liqlik: relay yotsa, ro'yxatdan o'tish yakunlanmaydi | Yuqori | Xat yuborish **hech qachon** biznes amalini to'xtatmaydi (fon vazifasi + `on_commit`). Yiqilgan xatlar `/management/emails/` da ko'rinadi, qayta urinish tugmasi bor, `alert_failed_emails` administratorga xabar beradi. Kabinet bildirishnomasi baribir yoziladi |
| 2 | Pochta qutisi o'lgan yoki xato yozilgan bo'lsa foydalanuvchi qulflanib qoladi | O'rta | Tasdiqlanmagan foydalanuvchi tizimga **kira oladi** va manzilini kabinetdan o'zi tuzatadi. Bundan tashqari administrator parolni tiklay oladi va manzilni tasdiqlangan deb belgilay oladi (sabab majburiy, auditga yoziladi) |
| 3 | Manzil tasdiqlanmagan holda ariza topshirilishi | O'rta | `require_verified_email` — servis qatlamida, ya'ni to'siqni chetlab o'tib bo'lmaydi (tugmani yashirish himoya emas) |
| 4 | Email metama'lumot orqali anonimlikni buzishi | O'rta | 7-bandga qarang: skan kengaytirildi va test bilan qulflandi |
| 5 | Gmail alias'lari FR-TEAM-005 ni chetlab o'tishi | Past | Talaba hujjati + administrator moderatsiyasi (6-band) |
| 6 | Google provayderiga bog'liqlik | Past | Parol bilan kirish har doim ishlaydi (4-band) |

---

## 10. Bog'liq hujjatlar

| Savol | Fayl |
|---|---|
| SMTP, mailpit, deliverability | `docs/deploy.md` → Mail |
| Qabul mezonlari qanday tekshiriladi | `docs/acceptance-checklist.md` |
| Administrator parolni qanday tiklaydi | `docs/admin-guide.md` |
| Jamoa qanday ro'yxatdan o'tadi | `docs/team-guide.md` |
| Hakam qanday ro'yxatdan o'tadi | `docs/judge-guide.md` |
| Qaysi manzil qaysi rolga ochiq | `docs/url-map.md` |
| Loyiha qoidalari | `CLAUDE.md` |
