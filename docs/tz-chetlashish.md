# Texnik topshiriqdan chetlashishlar — email → telefon

**Hujjat maqomi:** rasmiy qayd. Buyurtmachi bilan kelishilishi kerak.
**Sana:** 2026-08-20 · **Qamrov:** autentifikatsiya, bildirishnomalar, aloqa maydonlari
**Manba hujjat:** `international_digital_law_moot_texnik_topshiriq (1).md` (bundan keyin — **TZ**)

---

## 1. Nima uchun bu hujjat kerak

Platformaning texnik topshirig'i foydalanuvchi identifikatori sifatida **email
manzilini** ko'zda tutgan: kirish emaildan, tasdiqlash email havolasidan,
parolni tiklash emaildan, 14 ta hodisada esa foydalanuvchiga xat yuboriladi.

Buyurtmachi qarori bilan bu yechim **telefon raqamiga** almashtirildi va email
loyihadan **butunlay** olib tashlandi. Bu — TZ ning bir necha bandiga
to'g'ridan-to'g'ri tegadigan o'zgarish, shuning uchun u og'zaki emas,
**yozma qayd** sifatida rasmiylashtiriladi.

Hujjat har bir chetlashish uchun to'rt savolga javob beradi:
**nima o'zgardi · TZ da nima yozilgan · o'rniga nima qilindi · qanday xavf
qabul qilindi.**

## 2. Qarorning asosi

Buyurtmachining talabi: **ro'yxatdan o'tish imkon qadar sodda bo'lsin.**
Amaliy sabablar:

1. Maqsadli auditoriya — O'zbekiston OTM talabalari va huquqshunoslari.
   Ular uchun telefon raqami kundalik, email esa ikkilamchi identifikator.
2. Email tasdiqlash havolasi — ro'yxatdan o'tishning eng ko'p tashlab
   ketiladigan qadami: xat spamga tushadi, universitet pochtasi bloklaydi,
   ariza muddati esa cheklangan.
3. Chiquvchi SMTP relay tashkilotning IT-infratuzilmasiga bog'liqlik
   qo'shadi (relay, SPF/DKIM, yetkazib berish nazorati). Musobaqa
   platformasi uchun bu ortiqcha xavf va ortiqcha xarajat.
4. Barcha biznes-xabarlar allaqachon **kabinet bildirishnomasi**
   (TZ FR-NOT-002) orqali ham yuborilardi — ya'ni email ikkinchi,
   dublikat kanal edi.

---

## 3. Chetlashishlar — umumiy jadval

| # | TZ bandi | Asl talab (qisqacha) | Bizdagi yechim | Turi |
|---|---|---|---|---|
| 1 | **FR-AUTH-001** | Kirish email va parol orqali | Kirish **telefon raqami** va parol orqali | Almashtirildi |
| 2 | **FR-AUTH-002** | Email manzilini havola orqali tasdiqlash | **Bekor qilindi**; o'rniga qo'lda moderatsiya | Bekor qilindi |
| 3 | **FR-AUTH-003** | Foydalanuvchi email orqali parolni tiklaydi | **Administrator boshqaruv panelidan tiklaydi** + foydalanuvchi o'z parolini o'zgartira oladi | Almashtirildi |
| 4 | **FR-NOT-001** | 14 hodisada email yuboriladi | **Bekor qilindi**; 14 hodisaning hammasi FR-NOT-002 (kabinet bildirishnomasi) orqali yetkaziladi | Bekor qilindi |
| 5 | **FR-TEAM-005** | Talaba takroriyligi **email** bo'yicha nazorat qilinadi | Takroriylik **telefon raqami** bo'yicha nazorat qilinadi | Almashtirildi |
| 6 | **§9.14 / §12.2 `Team.contact_email`** | Jamoaning "rasmiy aloqa emaili" | Maydon o'chirildi; aloqa uchun `Team.phone` | O'chirildi |
| 7 | **§9.14 / §12.2 `TeamMember.email`** | Har bir talabaning emaili saqlanadi | `TeamMember.phone` bilan almashtirildi | Almashtirildi |
| 8 | **§12.2 `Coach.email`** | Murabbiyning emaili saqlanadi | Maydon o'chirildi; `Coach.phone` qoladi | O'chirildi |
| 9 | **FR-JUD-001 / §12.1 `User.email`** | Hakam ism-familiya, **email**, telefon kiritadi | Hakam ism-familiya va **telefon** kiritadi | Almashtirildi |
| 10 | **§12.1 `User.email_verified_at`** | Model maydoni | O'chirildi (2-band bilan birga) | O'chirildi |
| 11 | **§25, 21-mezon** | "Email xabarnomalar yuborilishi" | Qabul mezoni qayta yozildi — 7-bo'limga qarang | Qayta ta'riflandi |

**TZ ning o'zgarmagan bandlari:** FR-AUTH-004 (sessiya), FR-AUTH-006
(kirish urinishlarini cheklash), FR-NOT-002 (kabinet bildirishnomasi),
FR-NOT-003 (Celery), FR-AUD-* (audit).

**Yo'l-yo'lakay yopilgan bo'shliq:** FR-AUTH-005 (bloklash) shu fazagacha
umuman bajarilmagan edi — endi bajarildi (4.4-band).

---

## 4. Autentifikatsiya

### 4.1. FR-AUTH-001 — Kirish

> **TZ, FR-AUTH-001 — Login:**
> *"Tizimga kirish email va parol orqali amalga oshiriladi."*

**O'rniga nima qilindi.** Kirish **telefon raqami va parol** orqali amalga
oshiriladi. `AUTH_USER_MODEL` da `USERNAME_FIELD = "phone"`.

Telefon raqami bazada **doim bitta ko'rinishda** saqlanadi —
`+998XXXXXXXXX` (13 belgi). Buni ma'lumotlar bazasi darajasidagi
`CheckConstraint` (`user_phone_is_normalized_uz`) kafolatlaydi, ya'ni
qoidani chetlab o'tuvchi yozuv umuman yaratilmaydi.

Foydalanuvchi esa **xohlagan odatiy ko'rinishda** yozadi — `90 123 45 67`,
`+998 90 123-45-67`, `998901234567`, `8 90 123 45 67` va h.k. Barchasi bitta
nuqtada — `apps/common/phone.py` (`normalize_uz_phone`) da — yagona
ko'rinishga keltiriladi. Loyihada boshqa normalizatsiya nuqtasi **yo'q**:
foydalanuvchi menejeri, kirish formasi, ro'yxatdan o'tish formalari va
django-axes hook'i aynan shu funksiyani chaqiradi.

**Xavf va uni yumshatish.**

| Xavf | Chora |
|---|---|
| Hujumchi bitta akkauntga bir xil raqamning turli ko'rinishlari bilan kirishga urinib, django-axes cheklovini bir necha baravar oshirishi mumkin edi (email davrida bunday xavf yo'q edi) | `AXES_USERNAME_CALLABLE` → `apps/accounts/auth_hooks.py`: axes urinishni **normalizatsiyadan keyingi** raqam bo'yicha hisoblaydi. FR-AUTH-006 buzilmaydi |
| Kirish maydonining `maxlength` atributi model maydonidan olinadi; qisqa `max_length` bo'lsa foydalanuvchi probelli raqamni yoza olmay qolardi | `max_length = 32` (saqlanadigan ko'rinish 13 belgi bo'lsa ham). Qat'iy ko'rinishni validator va `CheckConstraint` ushlaydi |

### 4.2. FR-AUTH-002 — Email tasdiqlash

> **TZ, FR-AUTH-002 — Email tasdiqlash:**
> *"Yangi foydalanuvchi email manzilini maxsus havola orqali tasdiqlashi kerak."*

**O'rniga nima qilindi.** Bu talab **bajarilmaydi.** Ro'yxatdan o'tgan
foydalanuvchi darhol o'z kabinetiga kiradi; hech qanday tasdiqlash havolasi
yuborilmaydi va hech qanday tasdiqlash to'sig'i yo'q.

**Telefon raqami ham tasdiqlanmaydi.** SMS bildirishnoma TZ ning
**§26, 11-bandi** bilan MVP qamrovidan tashqarida qoldirilgan
(*"SMS bildirishnoma"*), demak SMS-kod yuborish yo'li ochiq emas.
Telefon — **faqat identifikator**, tasdiqlangan aloqa kanali emas.

**Tasdiqlash o'rniga nima ishonch beradi.** Musobaqada ishonch email
manzilidan emas, **qo'lda moderatsiyadan** keladi va bu mexanizm TZ da
allaqachon bor edi:

- jamoa arizasi `UNDER_REVIEW` holatidan o'tadi — administrator tasdiqlaydi,
  tuzatishga qaytaradi yoki rad etadi (FR-TEAM-*);
- hakam arizasi ham `UNDER_REVIEW` holatidan o'tadi (FR-JUD-*);
- talabalik maqomini tasdiqlovchi **hujjat** talab qilinadi va uni
  administrator ko'zdan kechiradi.

Ya'ni akkaunt ochish — hali ishtirok etish emas. Tasdiqlanmagan akkaunt
kabinetga kiradi, lekin **musobaqaga kirmaydi.**

**Qabul qilingan xavf.** Telefon tasdiqlanmagani uchun begona shaxs boshqa
birovning raqami bilan akkaunt ocha oladi. Yumshatuvchi omillar:
(a) ariza baribir moderatsiyadan o'tadi va hujjat talab qilinadi;
(b) takrorlangan raqam `unique` cheklovi bilan rad etiladi — bir raqamga
ikkinchi akkaunt ochilmaydi; (c) administrator akkauntni bloklay oladi
(FR-AUTH-005). Bu xavf **bilib turib qabul qilindi.**

### 4.3. FR-AUTH-003 — Parolni tiklash

> **TZ, FR-AUTH-003 — Parolni tiklash:**
> *"Foydalanuvchi email orqali parolni tiklay olishi kerak."*

**O'rniga nima qilindi — ikki mexanizm.**

**(a) Administrator tiklaydi.** Boshqaruv paneliga yangi bo'lim qo'shildi:

| Manzil | Vazifa |
|---|---|
| `/management/users/` | Foydalanuvchilar ro'yxati (rol va holat filtri, telefon/F.I.Sh. qidiruvi) |
| `/management/users/<uuid:pk>/` | Foydalanuvchi kartochkasi |
| `/management/users/<uuid:pk>/reset-password/` | Parolni tiklash (sabab majburiy) |
| `/management/users/<uuid:pk>/toggle-active/` | Hisobni bloklash/blokdan chiqarish — 4.4-bandga qarang |

Qoidalar:

- **Sabab majburiy** va audit jurnaliga yoziladi (FR-AUD-002).
- Yangi parol bo'sh qoldirilsa — tizim **kuchli vaqtinchalik parol**
  generatsiya qiladi va uni javob sahifasida **bir marta** ko'rsatadi.
- Parol hech qayerga saqlanmaydi, logga ham, audit jurnaliga ham,
  `messages` orqali sessiyaga ham tushmaydi — TZ **§21** talabiga muvofiq
  (*"Loglarda parol, token va maxfiy hujjat matni saqlanmaydi."*).
- Foydalanuvchiga **kabinet bildirishnomasi** ketadi: *"Your password was
  reset"*.
- Tiklash **django-axes blokini ham tozalaydi**: aks holda administrator
  "parolni tikladim" derdi, foydalanuvchi esa 15 daqiqa davomida baribir
  kira olmasdi va sababini ko'rmasdi.
- **Imtiyoz oshirishning oldi olingan:** oddiy administrator
  superadministratorning yoki boshqa administratorning parolini tiklay
  olmaydi — buni faqat superadministrator qila oladi. Hech kim o'z parolini
  bu oyna orqali tiklay olmaydi. Ruxsat **serverda** tekshiriladi, tugmani
  yashirish himoya hisoblanmaydi.

**(b) Foydalanuvchi o'z parolini o'zgartiradi.** `/accounts/password/`
sahifasi qo'shildi (avval loyihada umuman yo'q edi). Bu — administrator
bergan vaqtinchalik parolni almashtirishning odatiy yo'li.

**Xavf.** Parolni tiklash endi **inson jarayoni** bo'lib qoldi:
foydalanuvchi tashkilotchilar qo'mitasiga murojaat qilishi kerak, javob
darhol kelmaydi. Musobaqaning tig'iz kunlarida bu sezilarli ta'sir qilishi
mumkin. Yumshatish: kirish sahifasida qo'mitaning aloqa telefoni
ko'rsatiladi (`SiteSetting.contact_phone`), operatsion tayyorgarlik esa
`docs/admin-guide.md` da bayon qilingan.

**Ikkinchi xavf — shaxsni tekshirish.** Telefon tasdiqlanmagani uchun
"parolimni yo'qotdim" deb murojaat qilgan odamning haqiqatan ham akkaunt
egasi ekanini tizim tekshira olmaydi; buni **administrator qo'lda**
tekshiradi (ariza hujjatlari, universitet bilan aloqa). Aynan shuning uchun
tiklash amalida **sabab majburiy** va har bir amal auditda qoladi.

### 4.4. Yopilgan bo'shliq — FR-AUTH-005 (bloklash)

> **TZ, FR-AUTH-005 — Bloklash:**
> *"Administrator yoki superadministrator foydalanuvchini vaqtincha bloklay
> olishi kerak."*

**Bu chetlashish emas — aksincha, bajarilmay qolgan talab endi bajarildi.**
Bloklash boshqaruv panelida umuman yo'q edi. Yangi "Foydalanuvchilar"
bo'limi — uning tabiiy joyi bo'lgani uchun
`/management/users/<uuid:pk>/toggle-active/` shu fazada qo'shildi:

- sabab **majburiy**, audit jurnaliga `user.blocked` / `user.unblocked`
  bo'lib tushadi (FR-AUD-002);
- foydalanuvchiga ikkala holatda ham bildirishnoma ketadi;
- hisob **o'chirilmaydi** — `is_active=False`, ma'lumot va tarix joyida
  qoladi;
- blokdan chiqarilganda django-axes urinishlari ham tozalanadi;
- ruxsat qoidasi parol tiklashdagi bilan bir xil (imtiyoz oshirishga qarshi).

Bu 4.2-banddagi xavfning ham amaliy javobi: begona raqamga ochilgan hisob
bloklanadi, ariza esa sabab bilan rad etiladi.

---

## 5. Bildirishnomalar

### 5.1. FR-NOT-001 — Email

> **TZ, FR-NOT-001 — Email:**
> *"Quyidagi holatlarda email yuboriladi: email tasdiqlash; ariza yuborildi;
> tuzatishga qaytarildi; ariza tasdiqlandi/rad etildi; shifr biriktirildi;
> yangi rasmiy hujjat yoki izoh e'lon qilindi; memorandum topshirildi;
> deadline yaqinlashdi; hakamga ish biriktirildi; baholash deadline'i
> yaqinlashdi/o'tdi; raund jadvali e'lon qilindi yoki o'zgardi; e'tiroz
> qarori; natijalar e'lon qilindi; sertifikat tayyor."*

**O'rniga nima qilindi.** Platformadan **tashqariga hech qanday xabar
ketmaydi.** Yagona kanal — **FR-NOT-002**, kabinet ichidagi bildirishnoma
(`/notifications/`).

**Bironta xabar yo'qolmadi.** Buning sababi texnik: bildirishnoma servisi
avvaldan ham **har doim avval `Notification` yozuvini yaratardi**, xat esa
undan keyin yuborilardi. Ya'ni email o'chirilganda birinchi kanal joyida
qoladi. Quyidagi jadval TZ ning har bir bandi qayerdan kelib chiqishini
ko'rsatadi:

| TZ FR-NOT-001 bandi | Kabinet bildirishnomasi |
|---|---|
| Email tasdiqlash | ❌ **Oqim bekor qilindi** (FR-AUTH-002). O'rniga ro'yxatdan o'tishda **yangi** *"Welcome to the International Digital Law Moot"* bildirishnomasi |
| Ariza yuborildi | ✅ bor |
| Tuzatishga qaytarildi | ✅ bor |
| Ariza tasdiqlandi / rad etildi | ✅ bor |
| Shifr biriktirildi | ✅ bor (tasdiqlash xabari matnida shifr keladi) |
| Yangi rasmiy hujjat yoki izoh | ✅ bor |
| Memorandum topshirildi / qaytarildi | ✅ bor |
| Deadline yaqinlashdi | ✅ bor |
| Hakamga ish biriktirildi / qayta biriktirildi | ✅ bor |
| Baholash deadline'i yaqinlashdi / o'tdi | ✅ bor |
| Raund jadvali e'lon qilindi yoki o'zgardi | ⚠️ **Ochiq bo'shliq** — 5.2-bandga qarang |
| E'tiroz qarori | ✅ bor |
| Natijalar e'lon qilindi | ✅ bor |
| Sertifikat tayyor | ⚠️ **Ochiq bo'shliq** — 5.2-bandga qarang |

Parol tiklash xati (Django ning standart oqimi) ham yo'qoldi — uning
o'rnini **yangi** *"Your password was reset"* bildirishnomasi egalladi
(4.3-band).

### 5.2. Bu o'zgarish ochib bergan ikkita bo'shliq

TZ FR-NOT-001 da bor, lekin platformada **hech qachon hech qanday kanali
bo'lmagan** ikki hodisa aniqlandi:

1. **"Raund jadvali e'lon qilindi yoki o'zgardi"** — og'zaki raundlar
   modulida bildirishnoma umuman chaqirilmagan.
2. **"Sertifikat tayyor"** — sertifikat moduli faylni yaratadi, lekin
   qabul qiluvchiga xabar bermaydi.

Email davrida bu ko'rinmasdi, chunki hech kim "xat kelmadi" deb
tekshirmagan. FR-NOT-002 yagona kanal bo'lgach, bu **ochiq bo'shliq**
sifatida qayd etiladi. Ikkalasi ham qamrovga kiritilishi kerak;
`PLAN.md` dagi joriy fazada yopiladi.

### 5.3. Nima yo'qoldi va bu qabul qilinadimi

| Yo'qolgan imkoniyat | Baho |
|---|---|
| Foydalanuvchi platformaga kirmasdan xabardor bo'lishi | **Sezilarli.** Endi foydalanuvchi kabinetga kirib turishi kerak. Muddatlar kalendarda ochiq e'lon qilinadi, tashkilotchilar esa muhim xabarlarni odatdagi rasmiy kanallar (telegram, telefon) orqali dublikat qiladi |
| Xat yetkazib berilgani/o'qilgani haqidagi tasdiq | **Past.** `Notification` ning `unread/read` holati bundan aniqroq ko'rsatkich |
| Chiquvchi xatlar jurnali (`/management/emails/`) | **Yo'qoldi** — endi kerak emas. O'rnida `/management/users/` bo'limi |

---

## 6. Ma'lumotlar modeli

### 6.1. FR-TEAM-005 — bir talaba, bir jamoa

> **TZ, FR-TEAM-005 — Bir talaba — bir jamoa:**
> *"Bir talaba bitta mavsum davomida faqat bitta jamoa tarkibida bo'lishi
> mumkin. Takroriylik email, hujjat identifikatori va administrator
> tekshiruvi orqali nazorat qilinadi."*

**O'rniga nima qilindi.** Qoidaning o'zi **butunlay saqlanib qoldi** —
faqat takroriylikni aniqlash kaliti o'zgardi:

- **email** → **telefon raqami** (`TeamMember.phone`, majburiy maydon);
- solishtirishdan oldin raqam `apps/common/phone.py` orqali
  normalizatsiyadan o'tadi — ya'ni `90 123 45 67` va `+998901234567`
  **bitta talaba** deb tan olinadi, ko'rinish farqi qoidani chetlab
  o'tishga imkon bermaydi;
- tekshiruv ikki qatlamda ishlaydi: **bir jamoa ichida** takror a'zo va
  **shu mavsumdagi boshqa jamoalarda** o'sha raqam;
- TZ ning qolgan ikki tayanchi — **hujjat identifikatori** va
  **administrator tekshiruvi** — o'zgarmadi.

**Xavf.** Ikki talaba bitta telefon raqamidan foydalansa (masalan, oila
a'zolari yoki bir telefonli guruh) ikkinchisi ro'yxatdan o'ta olmaydi.
Bu — **qasddan tanlangan qattiqlik**: qoidani yumshatgandan ko'ra
administrator qo'lda ko'rib chiqqani afzal. Xato holat aniq xato matni
bilan chiqadi, jimgina rad etilmaydi.

### 6.2. Olib tashlangan aloqa maydonlari

TZ §9.14 va §12.2 quyidagi maydonlarni sanaydi. Buyurtmachi qarori bilan
**loyihada birorta ham email maydoni qolmadi** (bitta istisno — 6.3-band).

| Maydon | TZ dagi o'rni | Qaror | Izoh |
|---|---|---|---|
| `Team.contact_email` | §9.14 *"rasmiy aloqa emaili"*, §12.2 `contact_email` | **O'chirildi** | Jamoa bilan aloqa `Team.phone` va vakilning kirish raqami orqali |
| `TeamMember.email` | §9.14 *"email"*, §12.2 `email` | **`TeamMember.phone`** | FR-TEAM-005 ning yangi kaliti (6.1-band) |
| `Coach.email` | §12.2 `email` | **O'chirildi** | `Coach.phone` qoladi |
| `Certificate.recipient_email` | **TZ da yo'q** — loyihaning o'z qo'shimchasi edi | **O'chirildi** | TZ sertifikat uchun `recipient_reference` maydonini ko'zda tutadi; qabul qiluvchini aniqlashda endi aynan shu maydon ishlatiladi |
| `User.email`, `User.email_verified_at` | §12.1 | **O'chirildi** | `User.phone` bilan almashtirildi |
| `JudgeProfile.phone` | — | **O'chirildi** | Dublikat edi: endi `User.phone` majburiy va noyob, ikki nusxa vaqt o'tib ajralib ketardi. Hamma joyda `judge.user.phone` |

**Qabul qilingan xavf — sertifikatni qidirish.** Jamoa vakili o'z jamoasining
sertifikatini avval email bo'yicha topardi. Endi bog'lanish
`recipient_reference` (jamoa a'zosi / hakam identifikatori) orqali
quriladi. Bu maydon sertifikat yaratilayotganda **har doim** to'ldirilishi
shart — aks holda vakil sertifikatni **jimgina ko'rmay qoladi.** Holat
regressiya testi bilan qo'riqlanadi.

### 6.3. Nima o'zgarmadi

- **`SiteSetting.contact_email` qoladi.** Bu — tashkilotning **ochiq aloqa
  rekviziti**, saytning altbilimida va "Aloqa" sahifasida ko'rsatiladi
  (TZ §12 `contact_email`). U foydalanuvchi identifikatori emas va unga
  platforma xat yubormaydi — faqat ekranda ko'rsatiladi.
- **`Team.phone`, `Coach.phone` qoladi** va erkin matn bo'lib qolaveradi
  (qo'shimcha aloqa raqami). Ular `User.phone` bilan aralashmaydi:
  jamoaning/murabbiyning raqami ≠ vakilning kirish raqami, shuning uchun
  ularga `+998` cheklovi ham, noyoblik ham qo'yilmagan.
- **Audit jurnali o'zgarmaydi.** Eski audit yozuvlarining JSON tanasida
  email manzillari saqlanib qoladi. Bu **to'g'ri xatti-harakat**: audit
  yozuvi o'zgarmas (FR-AUD-003) va o'sha paytdagi holatni aynan aks
  ettirishi kerak. Yangi yozuvlar telefon raqamini saqlaydi.

---

## 7. Qabul mezonlariga ta'siri

TZ **§25** ning 25 ta qabul mezonidan **bittasi** boshqacha tekshiriladi.

> **TZ §25, 21-mezon:** *"Email xabarnomalar yuborilishi."*

**Yangi ta'rif (`docs/acceptance-checklist.md`, 21-band):**

> **Bildirishnomalar yetkaziladi.** `notify_user` ni chaqiradigan istalgan
> holat o'zgarishini keltirib chiqaring (jamoa tasdiqlash, hakamga ish
> biriktirish, e'tiroz qarori va h.k.) va qabul qiluvchining
> `/notifications/` sahifasida yangi **o'qilmagan** bildirishnoma
> paydo bo'lganini tasdiqlang. Xat yuborilmaydi — kanal bitta
> (TZ FR-NOT-002), sababi shu hujjatning 5-bo'limida.

Bundan tashqari checklist'ga **ikkita yangi band** qo'shildi (qamrov
kengaygani uchun; ular TZ §25 ni almashtirmaydi):

> **26. Administrator parolni tiklaydi.**
> `/management/users/<pk>/reset-password/` orqali sabab ko'rsatib parolni
> tiklang; vaqtinchalik parol bir marta ekranda ko'rsatilsin,
> `/management/audit/` da yozuv paydo bo'lsin va parol **audit tanasida ham,
> logda ham bo'lmasin**; foydalanuvchida "Your password was reset"
> bildirishnomasi paydo bo'lsin. Oddiy administrator superadministratorga
> urinsa — **403**.

> **27. Administrator hisobni bloklaydi** (TZ FR-AUTH-005 — shu paytgacha
> bajarilmagan edi, 4.4-band). Sabab ko'rsatib bloklang; hisob kira olmasin,
> `/management/audit/` da `user.blocked` paydo bo'lsin, foydalanuvchida
> bildirishnoma bo'lsin; blokdan chiqarilgach kirish qayta ishlasin.

Qolgan 24 mezon o'zgarmadi. **1-mezon** ("Barcha asosiy rollar login qila
olishi") ham o'zgarmagan — faqat login identifikatori boshqa.

---

## 8. Qamrovdan tashqarida qolgan narsalar

| Narsa | Asos |
|---|---|
| **SMS orqali telefonni tasdiqlash** | TZ **§26, 11-band**: *"SMS bildirishnoma."* — MVP qamroviga kirmaydi. Telefon faqat identifikator |
| **SMS bildirishnomalar** | Xuddi shu band |
| **Ikki faktorli autentifikatsiya** | TZ da yo'q |
| **Foydalanuvchining o'zi parolni tiklashi** | 4.3-band: bu endi administrator amali |

---

## 9. Qabul qilingan xavflar — yig'ma ro'yxat

Quyidagi xavflar **bilib turib qabul qilindi**. Har biri yuqorida batafsil
yozilgan; bu jadval — rahbariyat uchun bir sahifalik xulosa.

| # | Xavf | Ta'sir | Yumshatish |
|---|---|---|---|
| 1 | Telefon tasdiqlanmaydi — begona raqamga akkaunt ochish mumkin | O'rta | Qo'lda moderatsiya + `unique` cheklov + bloklash (FR-AUTH-005, 4.4-band) |
| 2 | Parolni tiklash inson jarayoniga aylandi — darhol bajarilmaydi | O'rta | Kirish sahifasida qo'mita telefoni; `/accounts/password/` orqali o'zi o'zgartiradi |
| 3 | Murojaat qilgan odamning shaxsini tizim tekshira olmaydi | O'rta | Administrator qo'lda tekshiradi; sabab majburiy; amal auditda qoladi |
| 4 | Foydalanuvchi platformaga kirmasa xabardor bo'lmaydi | O'rta | Muddatlar ochiq kalendarda; muhim xabarlar rasmiy kanallar orqali dublikat qilinadi |
| 5 | **Faqat O'zbekiston raqamlari** (`+998`) qabul qilinadi — chet ellik ishtirokchi mustaqil ro'yxatdan o'ta olmaydi | **Yuqori** | 10-bandga qarang |
| 6 | Bitta telefonli ikki talaba — ikkinchisi ro'yxatdan o'ta olmaydi | Past | Aniq xato matni; administrator qo'lda hal qiladi |
| 7 | Sertifikat `recipient_reference` to'ldirilmasa jimgina ko'rinmay qoladi | O'rta | Regressiya testi; maydon har doim to'ldiriladi |
| 8 | Eski audit yozuvlarida email manzillari qoladi | Past | To'g'ri xatti-harakat (FR-AUD-003, o'zgarmaslik) |

---

## 10. Alohida qayd — xalqaro ishtirokchilar

Musobaqa **xalqaro** ("International Digital Law Moot") va demo ma'lumotda
ham Qozog'iston va Qirg'iziston hakamlari/jamoalari bor. Joriy yechim esa
faqat **`+998`** bilan boshlanadigan raqamlarni qabul qiladi.

**Bu — bilib turib qabul qilingan cheklov**, lekin u qamrovga qaytishi
kerak. Hozirgi holat:

- **Vaqtinchalik yechim:** chet ellik ishtirokchi uchun administrator
  boshqaruv panelidan akkauntni O'zbekiston raqami bilan ochib beradi.
- **Texnik tayyorgarlik:** cheklov **bitta joyda** turadi —
  `apps/common/phone.py` dagi `UZ_PHONE_PATTERN`. Maydonning uzunligi esa
  (`max_length = 32`) xalqaro E.164 formatining maksimumidan ham katta
  qilib olingan. Ya'ni kelajakda boshqa davlat kodlarini qo'shish
  **ma'lumotlar bazasi migratsiyasisiz** amalga oshadi.
- **Tavsiya:** buyurtmachi bilan alohida muhokama qilinsin — birinchi
  xalqaro mavsumdan oldin yopilishi kerak bo'lgan band.

---

## 11. Bog'liq hujjatlar

| Savol | Fayl |
|---|---|
| Qabul mezonlari qanday tekshiriladi | `docs/acceptance-checklist.md` |
| Administrator parolni qanday tiklaydi | `docs/admin-guide.md` |
| Jamoa qanday ro'yxatdan o'tadi | `docs/team-guide.md` |
| Hakam qanday ro'yxatdan o'tadi | `docs/judge-guide.md` |
| Qaysi manzil qaysi rolga ochiq | `docs/url-map.md` |
| Serverga o'rnatish, `createsuperuser` | `docs/deploy.md` |
| Loyiha qoidalari | `CLAUDE.md` |
