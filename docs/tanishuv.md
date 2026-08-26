# Tanishuv — International Digital Law Moot platformasi

> **Kimga.** Loyihani birinchi marta ochayotgan tashkilot xodimiga. Dasturchi
> bo'lish shart emas — bu yerda kod o'qilmaydi.
>
> **Qancha vaqt.** 1-qism o'qishga ~15 daqiqa. 2-qism — kompyuter oldida
> ~60–90 daqiqa. 3-qism boshidan oxirigacha o'qish uchun emas: u savol
> berilganda kerakli ekranni topib beradigan ko'rsatkich.
>
> **Bu hujjatdagi har bir raqam koddan va jonli bazadan tekshirilgan**
> (2026-08-20 holatiga). Taxminiy hech narsa yo'q; noaniq narsalar oxirgi
> bo'limda alohida ajratilgan.

---

# QISM 1 — MOHIYAT

## 1.1 Bu nima

Toshkent davlat yuridik universiteti o'tkazadigan **"International Digital Law
Moot"** xalqaro talaba sud-musobaqasining rasmiy elektron platformasi.

Sud-musobaqa (*moot court*) — talabalar guruhlari o'ylab topilgan huquqiy ish
bo'yicha yozma ariza (memorandum) yozadigan, keyin haqiqiy hakamlar oldida
og'zaki himoya qiladigan tanlov. Platforma shu tanlovning **butun mavsumini**
boshidan oxirigacha olib boradi: ro'yxatdan o'tishdan tortib QR bilan
tekshiriladigan sertifikatgacha.

## 1.2 Qanday muammoni yechadi

Bunday tanlov an'anaviy usulda email va Excel bilan o'tkaziladi. Muammolar
har safar bir xil:

| An'anaviy usulda | Platformada |
|---|---|
| Memorandum pochtaga tushadi — kim qachon yuborgani bahsli | Server vaqti qayd etadi, kechikish **avtomatik** hisoblanadi |
| Kechikish jarimasi qo'lda, "kelishilgan holda" | Formula bitta, hamma uchun bir xil, kodda qat'iy |
| Hakamga fayl nomi bilan boradi: `TDYU_jamoasi_final.pdf` | Hakam **faqat shifrni** ko'radi: `IDL-2026-V1047` |
| Ballar Excel'da qo'shiladi — formula buzilsa bilinmaydi | Barcha hisob serverda, `Decimal` bilan, brauzerdan kelgan yig'indiga ishonilmaydi |
| Kim nimani o'zgartirgani noma'lum | Har bir muhim amal jurnalga tushadi, o'chirib bo'lmaydi |
| Sertifikatni Word'da soxtalashtirib bo'ladi | Har sertifikatda QR va tekshirish kodi, ochiq sahifada tekshiriladi |
| Sayt bir tilda | Interfeys ham, kontent ham uch tilda |

Bir jumlada: **platforma bahsli joylarni bahssiz qiladi.**

## 1.3 To'rtta o'rindiq

| Rol | Kim | Nima qiladi | Qayerga kiradi |
|---|---|---|---|
| **Jamoa** (`team`) | Talaba-vakil | Ariza, a'zolar, memorandum, savol, e'tiroz, natija | `/team/…` |
| **Hakam** (`judge`) | Baholovchi | Anketa, konflikt deklaratsiyasi, yozma baho, og'zaki baho | `/judge/…` |
| **Administrator** (`admin`) | Tashkilotchi | Mavsum, tasdiqlash, fabula, biriktirish, raundlar, natija, sertifikat | `/management/…` |
| **Superadministrator** (`superadmin`) | Bosh mas'ul | Yuqoridagilarning hammasi **+ sayt sozlamalari** | `/management/settings/` ham |

Oddiy tashrifchi rol sifatida saqlanmaydi — u shunchaki ochiq sahifalarni
ko'radi.

> **Nega Administrator sayt sozlamalarini o'zgartira olmaydi?** Chunki u yerda
> tashkilotchi nomi, rasmiy email va manzil turadi — bular saytning barcha
> sahifalarida ko'rinadigan rasmiy rekvizitlar. Ularni o'zgartirish huquqi
> ataylab bitta odamda qoldirilgan.

## 1.4 Mavsum yo'li

```mermaid
flowchart TD
    A[Mavsum ochiladi<br/>muddatlar, ball sozlamalari] --> B[Jamoalar va hakamlar<br/>ro'yxatdan o'tadi]
    B --> C[Administrator tasdiqlaydi<br/>jamoaga anonim shifr beriladi]
    C --> D[Fabula e'lon qilinadi]
    D --> E[Aniqlashtirish savollari<br/>to'plam bo'lib javob beriladi]
    E --> F[Memorandum topshiriladi<br/>antivirus + kechikish jarimasi]
    F --> G[Hakamlar biriktiriladi<br/>har memorandumga 2 hakam]
    G --> H[Yozma baholash<br/>30 balldan]
    H --> I[Og'zaki raundlar<br/>75 balldan, serverdagi taymer]
    I --> J[E'tirozlar]
    J --> K[Natija: 30% yozma + 70% og'zaki]
    K --> L[Sertifikatlar<br/>QR bilan tekshiriladi]
    L --> M[Mavsum arxivlanadi]
```

## 1.5 Uchta tayanch g'oya

Platformadagi ko'p qarorlar shu uchtasidan kelib chiqadi. Bularni tushunsangiz,
qolgani o'z-o'zidan tushunarli bo'ladi.

### G'oya 1 — Anonimlik

**Hakam jamoaning nomini hech qachon ko'rmaydi.** Faqat shifrni:
`IDL-2026-V1047` (`IDL` – mavsum yili – tasodifiy harf va 4 raqam).

Bu bitta joyda emas, hamma joyda amal qiladi:

- hakamning biriktirmalar ro'yxatida — shifr
- baholash varaqasida — shifr
- **fayl nomida ham** — jamoa `Bizning_jamoa_final.pdf` deb yuklasa ham, hakam
  `IDL-2026-H3615-respondent-v1.pdf` ni yuklab oladi
- hatto hakam o'z manfaatlar to'qnashuvini e'lon qiladigan formada ham jamoalar
  ro'yxati faqat shifr bilan chiqadi

Shifr faqat ariza **tasdiqlangandan keyin** beriladi.

### G'oya 2 — Hisob serverda

Ball, jarima, reyting, taymer — hammasi serverda hisoblanadi. Brauzerdan kelgan
yig'indiga ishonilmaydi.

Buning eng ko'rinadigan misoli — **og'zaki raund taymeri**. U brauzerda emas,
serverda yuradi: sahifani yangilasangiz ham, internet uzilib qayta ulansangiz
ham, vaqt to'g'ri joyidan davom etadi. Taymer holati har safar server soatidan
qayta hisoblanadi.

### G'oya 3 — Iz qoladi

Muhim amallar audit jurnaliga tushadi: kim, qachon, qaysi IP dan, nimani,
qanday qiymatdan qanday qiymatga o'zgartirgani. Hozir demo bazada **1205 ta**
yozuv bor.

Bu jurnalni **tahrirlab ham, o'chirib ham bo'lmaydi** — hatto Django'ning o'z
admin panelidan ham tugmalar olib tashlangan.

## 1.6 Ball qanday hisoblanadi

Bu — rahbariyat birinchi so'raydigan savol, shuning uchun aniq raqamlar bilan.

### Kechikish jarimasi

```
kechikish yo'q                →  0 ball
60 daqiqagacha kechikish      →  1 ball
undan keyin har boshlangan soat  →  +2 ball
```

**Haqiqiy misol (demo bazadan).** "Digital Themis" jamoasi
(`IDL-2026-H3615`) respondent memorandumini **95 daqiqa** kechiktirdi:

```
95 > 60  →  qo'shimcha soat = yuqoriga yaxlitlash((95−60)/60) = 1
jarima   = 1 + 2 × 1 = 3 ball
hakamlar o'rtachasi 20.00  →  yakuniy 20.00 − 3.00 = 17.00
```

### Yozma baho — 30 balldan

| Mezon | Maks |
|---|---|
| Huquqiy tahlil | 10 |
| Faktlar bilan ishlash | 5 |
| Manbalar | 3 |
| Tuzilma | 5 |
| Rasmiylashtirish | 7 |
| **Jami** | **30** |

Har bir memorandumni **2 hakam** mustaqil baholaydi, natija — ularning
o'rtachasi. Topshirilgan varaqani hakam **o'zgartira olmaydi**; faqat
administrator sabab ko'rsatib qayta ocha oladi.

### Og'zaki baho — 75 balldan

5 mezon × 15 ball. Raundda odatda **3 hakam** (soni albatta toq bo'lishi shart —
teng chiqmasligi uchun).

Taymer bo'limlari: **15 daqiqa** asosiy nutq → **3 daqiqa** javob →
**15 daqiqa** → **3 daqiqa**.

### Yakuniy ball — 30/70

```
yozma foizi   = (ikki memorandum o'rtachasi / 30) × 100
og'zaki foizi = (raundlar o'rtachasi / 75) × 100
yakuniy       = yozma% × 0.30 + og'zaki% × 0.70 − qo'shimcha jarimalar
```

**Haqiqiy misol (demo bazadan).** "Tashkent Cyber Advocates" (`IDL-2026-V1047`),
qoidabuzarlik uchun 2 ball jarima bilan:

```
yozma   = (26.50 + 25.50)/2 = 26.00  →  26.00/30 × 100 = 86.67
og'zaki = 64.50                      →  64.50/75 × 100 = 86.00
yakuniy = 86.67 × 0.30 + 86.00 × 0.70 − 2.00 = 84.20
```

Demo mavsumning to'liq reytingi:

| O'rin | Jamoa | Yozma % | Og'zaki % | Jarima | Yakuniy |
|---|---|---|---|---|---|
| 1 | Westminster Codebreakers | 90.00 | 82.00 | — | **84.40** |
| 2 | Tashkent Cyber Advocates | 86.67 | 86.00 | 2.00 | **84.20** |
| 3 | Silk Route Legal Minds | 78.33 | 76.67 | — | **77.17** |
| 4 | Digital Themis | 63.33 | 70.00 | — | **68.00** |

Teng ball chiqsa mashina uni og'zaki ball → yozma ball → g'alabalar soni
bo'yicha hal qiladi. Bularning hammasi ham teng bo'lsa, tizim **o'zi qaror
qabul qilmaydi** — natijani `admin_decision_required` deb belgilab, odamga
uzatadi.

## 1.7 Uch til

Sayt **o'zbek** (asosiy, prefikssiz), **rus** (`/ru/`) va **ingliz** (`/en/`)
tillarida ishlaydi.

Muhim farq: nafaqat menyular, balki **kontentning o'zi ham** uch tilda.
Yangilik, hujjat nomi, FAQ javobi, "Tanlov haqida" sahifasi — har biri bazada
uchta ustunda saqlanadi. Rus tilidagi tashrifchi ruscha matnni ko'radi.

Agar biror til to'ldirilmagan bo'lsa, sayt **o'zbekchaga tushadi** — sahifa hech
qachon bo'sh chiqmaydi.

---

# QISM 2 — QO'LDA YURIB KO'RISH

Bu qism o'qish uchun emas — **kompyuter oldida bajarish uchun**. Har bosqich
bir necha daqiqa.

## Tayyorgarlik

**Manzil:** `http://localhost:8350`
(ofis tarmog'idan tashqarida bo'lsangiz avval SSH tunnel oching:
`ssh -p 62250 -N -L 8350:127.0.0.1:8350 dev1@195.158.6.58`)

**Kirish email manzili bilan.** Foydalanuvchi identifikatori — **email
manzili** (`/accounts/login/` dagi maydon shuni so'raydi). Katta yoki kichik
harfda yozishingiz farqi yo'q — `Rep0001@Demo.Moot.Invalid` va
`rep0001@demo.moot.invalid` bitta hisobga olib boradi, chunki manzil bazada
doim kichik harfda saqlanadi. Sababi va TZ dan chetlashish qaydi:
`docs/tz-chetlashish.md`.

**Hisoblar.** Kirish **email manzili** bilan. Manzilni katta-kichik harfda
aralashtirib yozsangiz ham bir xil ishlaydi — normalizatsiya
`apps/common/email.py` da bitta joyda bajariladi.

Quyidagi jadvaldagi **yorliq** (`rep8`, `judge1`, `admin` …) — bu hujjatning
o'z qisqartmasi, tizimga kiritiladigan qiymat emas. Kirish uchun o'ng
ustundagi email manzili teriladi.

| Rol | Yorliq | Email (kirish) | Parol | Nima uchun foydali |
|---|---|---|---|---|
| Jamoa | `rep8` | `rep0008@demo.moot.invalid` | `MootDemo2026!` | `draft` holat — hamma narsa tahrirlanadi |
| Jamoa | `rep3` | `rep0003@demo.moot.invalid` | `MootDemo2026!` | kechikish jarimasi 3 ball ko'rinadi |
| Jamoa | `rep1` | `rep0001@demo.moot.invalid` | `MootDemo2026!` | to'liq yo'l: memorandum + natija + jarima |
| Hakam | `judge1` | `judge0001@demo.moot.invalid` | `MootDemo2026!` | tasdiqlangan manfaatlar to'qnashuvi bor |
| Hakam | `judge4` | `judge0004@demo.moot.invalid` | `MootDemo2026!` | tahrirlanadigan baholash varaqasi bor |
| Administrator | `admin` | `admin@moot.uz` | `MootAdmin2026!` | butun boshqaruv paneli |
| Superadministrator | `superadmin` | `superadmin@moot.uz` | `MootAdmin2026!` | qo'shimcha: sayt sozlamalari |

> **Manzillarni qayerdan olasiz.** Demo manzillar `<rol><tartib-raqami>@demo.moot.invalid`
> naqshi bilan `seed_showcase` tomonidan beriladi (`admin`/`superadmin` esa
> `seed_demo`dan, `@moot.uz` da) — bu domen RFC 2606 bo'yicha band qilingan va
> hech qachon hal bo'lmaydi, ya'ni demo hisobga haqiqiy xat hech qachon
> ketmaydi. Aniq ro'yxatni administrator sifatida **`/management/users/`**
> sahifasida ko'rasiz — u yerda rol bo'yicha filtrlab, ism bo'yicha
> qidirasiz. **Namoyishdan oldin bu jadvalni to'ldirib qo'ying** va
> manzillarni yorliqqa saqlang; sahna ustida qidirib o'tirmang.

**To'rtta ogohlantirish — boshlashdan oldin o'qing:**

1. **Kabinetga menyudan havola yo'q.** Kirgandan keyin bosh sahifaga tushasiz.
   `/team/` va `/judge/` ni **manzil satriga qo'lda** yozish kerak. Ichki
   sahifalar (`/team/memorandums/`, `/team/results/` …) ham shunday.
2. **5 marta noto'g'ri parol → 15 daqiqa blok.** Parolni ehtiyot bo'lib kiriting.
3. **Taymer operator havolalari 2026-08-14 da muddati tugagan.** 6-bosqichda
   yangisini o'zingiz olasiz.
4. **"Parolni unutdim" endi ishlaydi, lekin demo hisoblar uchun ishlatmang.**
   `/accounts/password/reset/` xat yuboradi (dev muhitida — mailpit'ga,
   `http://127.0.0.1:8025`), ammo demo manzillar `.invalid` domenida — u yerga
   hech qachon xat yetib bormaydi. Demo hisoblarning paroli yuqorida yozilgan,
   uni yo'qotmang. Haqiqiy hisob uchun bu yo'l ishlaydi; pochta qutisi o'lgan
   yoki xato yozilgan bo'lsa, zaxira yo'l — administrator
   `/management/users/<id>/reset-password/` orqali.

---

## 0-bosqich · Ro'yxatdan o'tish (ixtiyoriy, 1 daqiqa)

**Kim:** hech kim (chiqib turing) · **Manzil:** `/register/team/`

Yangi jamoa vakili sifatida hisob oching: **email manzili, ism, familiya,
parol.**

**Nima bo'ladi:** hech qanday kutish yo'q — **darhol kabinetga tushasiz** va
`/notifications/` da sizni xush kelibsiz bildirishnomasi kutib turadi. Fonda
esa tasdiqlash havolasi bilan xat navbatga qo'yiladi (dev muhitida u
tashqariga chiqmaydi — mailpit ushlab qoladi, `http://127.0.0.1:8025`).

**Nega shunday:** hisob darhol ochilishi va ariza topshirish — ikki xil
narsa. Manzilni tasdiqlamasdan ham kabinetga kirib, arizani to'ldirish
mumkin — faqat **topshirish** (`/team/submit/`) tasdiqlangan manzil talab
qiladi (FR-AUTH-002). Ishonch shunda ham email tasdiqlashning o'zidan emas,
**qo'lda moderatsiyadan** keladi: ariza baribir administrator ko'rigidan
o'tadi va talabalik hujjati talab qilinadi.

**Sinab ko'ring:** o'sha manzilni boshqa registrda yozib (masalan katta
harflar bilan) yana bir hisob ochishga urinib ko'ring — *"bu email manzili
bilan hisob allaqachon mavjud"* xatosi chiqadi. Registr qoidani chetlab
o'tishga imkon bermaydi: bitta manzilga bitta hisob.

> Mailpit'da xatni oching va tasdiqlash havolasini bosing — manzil
> **tasdiqlangan** deb belgilanadi. `/management/emails/` da esa administrator
> shu xatning yuborilganini (holati: `queued` → `sent`) kuzatib boradi.
> Batafsil ketma-ketlik: `docs/rollar-boyicha-sinov.md`.

> Bu sinov hisobi demo ma'lumotda qolib ketadi. Namoyishdan keyin uni
> `/management/users/` ro'yxatidan toping va **bloklab** qo'ying (sabab:
> "namoyish uchun ochilgan sinov hisobi") — demo bazasi toza tursin.
> Bu bloklash amalining o'zi ham ko'rsatishga arzigulik: **X13b**.

---

## 1-bosqich · Mehmon ko'zi bilan

**Kim:** hech kim (login qilmang)

Ketma-ket oching: `/` → `/news/` → `/documents/` → `/calendar/` → `/results/`
→ `/faq/`

Keyin yuqoridagi til almashtirgichdan **RU**, so'ng **EN** ni bosing.

**Nimaga e'tibor bering:** til almashganda menyular emas, **matnning o'zi**
o'zgaradi — yangiliklar sarlavhasi, FAQ savollari, hujjat nomlari. 8 ta
yangilikning ham, 10 ta FAQ ning ham uchala tili to'ldirilgan.

`/results/` da 4 jamoaning yakuniy reytingi turibdi — 1.6-bo'limdagi jadval
aynan shu.

---

## 2-bosqich · Sertifikatni tekshirish

**Kim:** hech kim · **Manzil:** `/certificates/verify/`

Maydonga `IDL-2026-C00001` yozib **Tekshirish** ni bosing. Keyin
`SOXTA123` yozib qayta bosing.

**Nima ko'rasiz:** birinchisida yashil "Sertifikat haqiqiy" + egasining ismi,
toifasi va mavsumi. Ikkinchisida — "topilmadi".

**Nega muhim:** sertifikat egasi ma'lumoti ko'rinadi, lekin **ball va o'rin
ko'rsatilmaydi** — tekshirish uchun kerak emas, ortiqcha ma'lumot berilmaydi.
Sertifikat faylini esa faqat 32 belgili tekshirish kodi bilan yuklab olish
mumkin: seriya raqami bilan urinish 404 qaytaradi, `/media/…` orqali to'g'ridan
to'g'ri kirish ham 404.

---

## 3-bosqich · Jamoa o'rindig'i: ariza

**Kim:** `rep8` · **Manzil:** `/accounts/login/` → keyin qo'lda `/team/`

Kabinetdagi bosqichlar ro'yxatini ko'ring. **A'zolar** bo'limiga kiring.

**Sinab ko'ring:** a'zolardan bittasini o'chirib, arizani topshirmoqchi bo'ling.

**Nima bo'ladi:** *"kamida 2 a'zo"* xatosi chiqadi va ariza topshirilmaydi.

**Nega muhim:** bu qoida brauzerda emas, **serverda** tekshiriladi. Jamoada
2–4 a'zo, ko'pi bilan 1 murabbiy bo'lishi kerak; bitta oliy ta'lim
muassasasidan odatda 1 ta jamoa qatnashadi.

---

## 4-bosqich · Jamoa o'rindig'i: memorandum va jarima

**Kim:** `rep3` · **Manzil:** `/team/` → qo'lda `/team/memorandums/`

Respondent memorandumini oching, **Versiyalar** ro'yxatiga qarang.

**Nima ko'rasiz:** kechikish **95 daqiqa**, jarima **3 ball** — 1.6-bo'limdagi
formula aynan shu yerda ishlagan. Fayl nomi `IDL-2026-H3615-respondent-v1.pdf`,
ya'ni jamoa nomi yo'q.

**Nega muhim:** memorandum yuklanganda u avval **antivirusdan** o'tadi. Antivirus
ishlamayotgan bo'lsa, fayl "toza" deb hisoblanmaydi — xato holatida qoladi va
hakamgacha bormaydi. Fayl hajmi chegarasi 20 MB.

> Demo fayllarni yuklab olsangiz 4 baytlik bo'sh fayl chiqadi — bu seeder
> xususiyati, nosozlik emas.

---

## 5-bosqich · Hakam o'rindig'i: anonimlik chegarasi

**Kim:** `judge1` · **Manzil:** `/judge/` → `/judge/conflicts/` →
`/judge/assignments/`

Avval manfaatlar to'qnashuvi deklaratsiyasini, keyin biriktirmalar ro'yxatidan
bittasini oching.

**Nimaga e'tibor bering:** **hech qayerda jamoa nomi yoki universitet nomi
yo'q.** Konflikt e'lon qilinadigan formada ham jamoalar faqat shifr bilan
ro'yxatlangan. Bu — 1.5-bo'limdagi 1-g'oyaning amaldagi ko'rinishi.

Topshirilgan baholash varaqasi **faqat o'qish uchun** ochiladi. Tahrirlanadigan
varaqani ko'rmoqchi bo'lsangiz, `judge4` bilan kiring.

---

## 6-bosqich · Administrator o'rindig'i: operator havolasi

**Kim:** `admin`

Kirgandan keyin sahifa tepasida **sariq chiziq** paydo bo'ladi — undagi
**Boshqaruv paneli** havolasini bosing. Keyin: *Baholash → Og'zaki raundlar* →
raundlardan birini oching → **Operator havolasini berish**.

**Havolani darhol nusxalang** — u qayta ko'rsatilmaydi.

**Nega shunday:** havola `/timer/<raund>/<token>/` ko'rinishida bo'ladi va
**login talab qilmaydi** — zalda taymerni yurituvchi odam tizimda hisobga ega
bo'lishi shart emas. Shuning uchun tokenning o'zi bazada saqlanmaydi, faqat
uning kriptografik izi saqlanadi, va **8 soatdan keyin muddati tugaydi**.

> Yuqoridagi foydalanuvchi menyusida "Boshqaruv" bandi ko'rinmasligi mumkin —
> sariq chiziqdan boring.

---

## 7-bosqich · Taymer: serverda hisoblanishining isboti

**Kim:** hech kim · **Manzil:** nusxalangan havola, **inkognito oynada**

1. **Start** ni bosing
2. 10 soniya kuting
3. **Pauza**
4. Sahifani **F5** bilan yangilang
5. **Davom ettirish**

**Nima ko'rasiz:** sayt menyusi yo'q, faqat taymer ekrani. Jamoalar shifr bilan.
Sahifani yangilaganingizdan keyin ham vaqt **to'g'ri joyidan** davom etadi.

**Sinab ko'ring:** eski (muddati tugagan) havolani oching — **403** qaytadi.
Ya'ni mexanizm haqiqatan ishlaydi.

**Nega muhim:** bu 1.5-bo'limdagi 2-g'oyaning eng ko'rinadigan isboti. Zaldagi
noutbuk o'chib qolsa ham raund vaqti yo'qolmaydi.

---

## 8-bosqich · Administrator: natija, audit, hisobot

**Kim:** `admin`

| Manzil | Nima qilasiz | Nima ko'rasiz |
|---|---|---|
| `/management/results/` | Natijalar jadvalini oching | 30/70 hisobi ustunlar bilan yoyilgan |
| `/management/audit/` | `certificate.issued` bo'yicha filtrlang | 1205 yozuv; har birida kim/qachon/qaysi IP/oldingi va keyingi qiymat. **Tahrirlash va o'chirish tugmasi yo'q** |
| `/management/reports/` | Mavsumni tanlang → **Reyting** ni XLSX qilib yuklang | 9 xil hisobot; mavsum tanlanmasa xato qaytadi |

---

## 9-bosqich (ixtiyoriy) · Superadministrator

**Kim:** `superadmin` · **Manzil:** `/management/settings/`

Bu yerda tashkilotchi nomi, rasmiy email, manzil va ijtimoiy tarmoq havolalari
turadi — uch tilda.

> Bu yerdagi email — **tashkilotning ochiq rekviziti**, saytda ko'rsatiladigan
> aloqa manzili (`SiteSetting.contact_email`). Bu foydalanuvchi identifikatori
> emas — u har bir hisobning o'z `email` maydonida, bu yerdan mustaqil turadi.
> Platforma bu manzilga ham, boshqa hech qaysi manzilga ham xat yubormaydi —
> bu faqat **ko'rsatiladigan** rekvizit, kirish yoki xabar kanali emas.

**Sinab ko'ring:** emailni o'zgartiring va saqlang, keyin `/contact/` va
istalgan sahifaning altbilimiga qarang — darhol yangilangan bo'ladi.

**Keyin `admin` bilan kirib** xuddi shu manzilni ochib ko'ring —
**403** olasiz. Rol chegarasi shu yerda ko'rinadi.

---

# QISM 3 — SAVOL → EKRAN KO'RSATKICHI

> **Kimga.** Platformani rahbariyat va hamkasblarga ko'rsatayotgan xodimga.
> Bu qism boshidan oxirigacha o'qish uchun emas — **savol berilgan paytda
> kerakli qatorni topib, o'sha ekranni ochish uchun**.
>
> **Qanday ishlatiladi.** Har qator: *savol → bir jumlalik javob → qaysi hisob →
> qaysi manzil → ekranda nima ko'rinadi.* Jadval ostidagi abzatslar — faqat
> chalkashtiradigan joylarga izoh.
>
> **Manzillar va HTTP javoblari 2026-08-20 kuni jonli tizimda
> (`http://localhost:8350`) tekshirilgan.** Istisno: telefondan email kirishga
> o'tgandan keyin qayta yozilgan qatorlar (**X4**, **X5**, **X7**, **X7a**,
> **X10**, **X13**, **X13b**) — ular namoyishdan oldin qayta tekshirilishi
> kerak.
>
> Kirish **email manzili** bilan. Jamoa va hakam paroli — `MootDemo2026!`,
> administrator va superadministrator paroli — `MootAdmin2026!`
> bilan (manzillar Tayyorgarlik bo'limidagi jadvalda). Kabinet manzillariga
> menyudan havola yo'q — ularni **qo'lda terasiz** yoki oldindan yorliqqa
> qo'yasiz (3.2-bo'limga qarang).

---

## 3.1 Eng ko'p so'raladigan 7 ta savol

| # | Savol | Qayerga qarang |
|---|---|---|
| 1 | "Hakam baribir kim yozganini bilib qoladi-ku" | **A1 · A2 · A3** |
| 2 | "84,20 raqami qayerdan chiqdi? Boshidan oxirigacha ko'rsata olasizmi?" | **B5** |
| 3 | "Kechikish jarimasini kim qo'yadi, formula nima?" | **M2 · M3** |
| 4 | "Zalda internet uzilsa raund vaqti yo'qoladimi?" | **R1 · R4** |
| 5 | "Bitta odam kirib hamma narsani o'zgartira oladimi? Iz qoladimi?" | **X4 · X8 · B7** |
| 6 | "Sertifikatni Word'da soxtalashtirib bo'ladi-ku" | **S1 · S3** |
| 7 | "Ma'lumotlar qayerda yotadi, chet elga nimadir chiqadimi?" | **X1 · X2** |

---

## 3.2 Namoyishdan oldin — tayyorgarlik ro'yxati

**A. Brauzer profillari** (bir brauzerda bir vaqtda bitta sessiya bo'ladi — profillarsiz bir-birini uzib qo'yadi):

| Profil | Hisob | Nima uchun |
|---|---|---|
| Profil 1 | `admin` | boshqaruv paneli, audit, natijalar |
| Profil 2 | `judge1` | anonimlik, konflikt (topshirilgan varaqalar) |
| Profil 3 | `rep3` | memorandum, kechikish, fayl xatolari |
| Inkognito | login yo'q | ochiq portal, sertifikat tekshirish, taymer operator havolasi |
| Zaxira | `judge4` / `rep1` / `rep2` / `rep8` / `superadmin` | B2, B12, M10, X11, X4 uchun almashtiriladi |

**B. Oldindan ochiladigan yorliqlar** (menyuda yo'q, qo'lda teriladi):
`/team/memorandums/` · `/team/memorandums/respondent/versions/` · `/team/memorandums/respondent/upload/` · `/team/results/` · `/team/schedule/` · `/judge/assignments/` · `/judge/conflicts/` · `/judge/rounds/` · `/management/written-evaluations/scores/` · `/management/results/` · `/management/audit/` · `/management/settings/` · `/management/users/` · `/certificates/verify/` (faqat altbilimda).

**C. Taymer operator havolasi.** Demo tokenlari eskirgan. Havolani **namoyish kunining o'zida** oling: `admin` → `/management/rounds/rounds/b8f741db-f1e1-4fca-a7e3-b63ad4111dd1/` → **"Operator havolasini berish"** → **darhol nusxalang** (qayta ko'rsatilmaydi). Muddati — 8 soat.

**D. Auditda IP ko'rinishi uchun.** Eski demo yozuvlarida `IP manzil: —` turadi (skript orqali yaratilgan). Namoyishdan oldin **C bandidagi amalni brauzerdan** bajaring — keyin `/management/audit/` ning **eng yuqoridagi** yozuvida IP ham, brauzer nomi ham chiqadi.

**E. Sinov fayllari** (ichi bo'sh bo'lsa ham bo'ladi — xatolar fayl nomidan kelib chiqadi):
`Digital_Themis_final.pdf` · `IDL-2026-H3615-Digital-Themis.pdf` · `IDL-2026-H3615-respondent-v2.exe` · 21 MB'lik `IDL-2026-H3615-respondent-v9.pdf` · `guvohnoma.zip`.

**F. Tegmaydigan joylar:**

1. **`/admin/` ni ochmang** — demo `DEBUG=True` rejimida ishlaydi va 404 sahifasi butun URL xaritasini oshkor qiladi. O'rniga `/django-admin/` (X5).
2. **Muddatni uzaytirish formasini yubormang** (M6) — 4 ta jamoaga bildirishnoma ketadi.
3. **Qayta biriktirishda faqat `judge1` ni tanlang** (N3) — boshqasi tanlansa amal haqiqatan bajariladi.
4. **Bloklash sinovini faqat mavjud bo'lmagan email bilan** qiling (X7) —
   haqiqiy hisobning manzilini ishlatsangiz demoni o'zingiz 15 daqiqaga
   to'xtatasiz.
5. **`/certificates/verify/` ga ketma-ket ko'p so'rov yubormang** — o'zingizni 10 daqiqaga bloklaysiz (X12).
6. **403 sahifalari bezaksiz** ("403 Forbidden", 135 bayt) — bu nosozlik emas, serverning rad javobi. Oldindan aytib qo'ying.

---

## 3.3 Anonimlik

| # | Savol | Javob (1 jumla) | Hisob | Manzil | Ekranda nima |
|---|---|---|---|---|---|
| **A1** | Hakam jamoa nomini ko'radimi? | Hakamning birorta ekranida jamoa ham, OTM ham yo'q — faqat shifr, va bu ogohlantirish sahifaning o'zida yozilgan | `judge1` | `/judge/assignments/` → `/judge/assignments/e34338c2-4351-48f2-83de-24b145e78131/` | Sariq izoh: *"Memorandumlar faqat shifr orqali ko'rsatiladi. Jamoa va OTM nomlari hakamlarga hech qachon oshkor qilinmaydi."* Ustunlar: Jamoa shifri · Tomon · Muddat · Holat. Varaqa sarlavhasi: **"Anonim baholash · IDL-2026-H3615"** |
| **A2** | Fayl nomidan bilinmaydimi? | Hakamga fayl **server qayta yasagan** shifrli nom bilan tushadi | `judge1` | `/files/assignments/e34338c2-…/memorandum.pdf` | Brauzer saqlaydigan nom: **`IDL-2026-H3615-respondent-v1.pdf`** |
| **A3** | Jamoa fayl nomiga o'z nomini yozsa? | Server fayl nomida shifr borligini talab qiladi va jamoa/OTM nomining har bir so'zini taqiqlaydi — yuklash shu yerda to'xtaydi | `rep3` | `/team/memorandums/respondent/upload/` | **"Fayl nomida shifringiz IDL-2026-H3615 bo'lishi shart: Digital_Themis_final.pdf"** / **"Fayl nomi jamoangiz yoki OTM nomini oshkor qilmasligi kerak ("digital"): …"** |
| **A4** | Hujjat **ichiga** yozsa-chi? | Mashina faqat fayl xossalarini (PDF `/Author`, DOCX `author` …) tekshiradi, matn ichini emas — matndagi oshkorlikni hakam bir bosishda belgilaydi | `admin` + `judge4` | `/management/memorandums/8b5a0b84-ae76-4111-8d3e-9e8491961d4e/` ; `/judge/assignments/2f437c0d-…/` | Adminda: **"Anonimlik holati — O'tdi"**, pastda **"Anonimlik (FR-MEM-005)"** bloki (*Passed / Flagged for Review* + *Reason*). Hakamda: katakcha **"Hujjat jamoa shaxsini oshkor qiladi"** |
| **A5** | Konflikt e'lon qilgan hakam o'sha jamoani oladimi? | Deklaratsiya biriktirish algoritmining **ichiga** kiradi — TDYU bo'yicha to'qnashuv e'lon qilgan hakam TDYU jamoasini na yozma, na og'zaki bosqichda olmaydi | `judge1`, solishtirish uchun `judge4` | `/judge/conflicts/` → `/judge/assignments/` → `/judge/rounds/` | Konfliktda: *"Tashkent State University of Law (TDYU) · To'qnashuv bor · Tasdiqlangan"*. Biriktirmalarda **4 qator** — `H3615`, `J5379`, `H3945×2`; **`IDL-2026-V1047` yo'q**. `/judge/rounds/`: judge1 da 2 qator (faqat 1-raund), judge4 da 4 qator |
| **A6** | Jamoa kim baholaganini bilib oladimi? | Yo'q — jamoa kabinetida hakam haqida hech narsa, hatto ismi ham ko'rsatilmaydi | `rep1` | `/team/results/` | Faqat raqamlar: **Yakuniy 84,20 · O'rin 2 · G'alabalar 1 · Yozma % 86,67 · Og'zaki % 86,00**; hakam nomi ham, alohida ballar ham yo'q |
| **A7** | Shifr qayerdan chiqadi? Uni taxmin qilib bo'ladimi? | Shifr tasdiqlash paytida kriptografik tasodifiy generator bilan beriladi va **ochiq saytning birorta sahifasida chiqmaydi** | `admin`, keyin loginsiz | `/management/audit/?action=team.code_assigned` → yozuvni oching; keyin `/results/` | Auditda: **Keyin `{"anonymous_code": "IDL-2026-H3945"}`**. Ochiq `/results/` da jamoa **nomlari** bor, `IDL-2026-` matni esa **0 marta** uchraydi |
| **A8** | Og'zaki raundda-chi, zalda hammasi ko'rinadi-ku? | Jamoa u yerda ham faqat shifr bilan; **notiqlarning ismlari esa ataylab** ochiq, chunki eng yaxshi notiq mukofoti ismga beriladi | `judge1` | `/judge/rounds/b8f741db-…/evaluate/cf98b711-…/` | **"Og'zaki baholash — IDL-2026-H3945"**, pastda **"Notiq ballari"**: *Zarina Abdurahimova · 85,50 · Eng yaxshi notiqqa nomzod: Ha* |

**A4 bo'yicha halol qism.** Demo bazada **belgilangan (flagged) memorandum 0 ta** va hakam bayrog'i qo'yilgan baho ham 0 ta — mexanizmni ko'rsatasiz, tayyor misol yo'q. Bundan tashqari hakam katakchani belgilasa, u **audit jurnaliga tushadi, lekin memorandum holatini avtomatik "Belgilangan"ga o'tkazmaydi** — buni administrator alohida ko'radi.

**A5 davomi — eng kuchli qism.** Admin bilan o'sha hakamga **qaytarib berishga urinish** rad etiladi: N3-qatorga qarang.

---

## 3.4 Ball va adolat

| # | Savol | Javob (1 jumla) | Hisob | Manzil | Ekranda nima |
|---|---|---|---|---|---|
| **B1** | 30/70 raqamini kim o'ylab topgan, kodga qotirilganmi? | Kodda emas — mavsum sozlamasida turadi, ekranda ko'rinadi va nizom o'zgarsa administrator tahrirlaydi | `admin` | `/management/seasons/f823df34-3d2a-4a58-ba96-b2ecec0541b9/` | *Yozma vazni **30,00%** · Og'zaki vazni **70,00%** · Yozma maks **30,00** · Og'zaki maks **75,00** · O'nlik qadam 0,50 · Teng ballda ustunlik: oral, written, wins, judges_decision, admin_decision* |
| **B2** | Hakam o'z bilganini yozaveradimi? | Bitta umumiy raqam emas — beshta mezon bo'yicha, tizim o'zi qo'shadi va 30 dan oshirmaydi | `judge4` | `/judge/assignments/2f437c0d-b317-4910-80e4-acea105b4bb6/` | Huquqiy tahlil /10 · Faktlar /5 · Manbalar /3 · Tuzilma /5 · Rasmiylashtirish /7, pastda **"Joriy jami: … / 30"** — har raqam kiritilganda jonli yangilanadi |
| **B3** | Og'zaki raundda mezon bormi? | Beshta mezon, har biri 15 balldan, jami 75 — varaqa topshirilgach qulflanadi | `judge1` | `/judge/rounds/` → `/judge/rounds/b8f741db-…/evaluate/cf98b711-…/` | *Huquqiy bilim 12,50/15 … Odob-axloq 12,50/15 · **Jami 62,50/75***, ostida *"Topshirilgan baholashlar qulflanadi…"* |
| **B4** | Bir memorandumga necha hakam qaraydi? | Ikki hakam mustaqil baholaydi, tizim o'rtachani oladi va jarimani ayiradi — ikkala ball ham bitta jadvalda ochiq | `admin` | `/management/written-evaluations/scores/` | `IDL-2026-H3615 · Javobgar · **20,50 · 19,50 · 20,00 · 3,00 · 17,00**`; `IDL-2026-H3945 · Da'vogar · 28,00 · 27,00 · 27,50 · 0,00 · 27,50` (hakam ismi yozilmaydi) |
| **B5** | **84,20 qayerdan chiqdi?** | To'rt sahifada boshidan oxirigacha ko'rsatiladi — yashirin qadam yo'q | `admin` | `scores/` → `/management/rounds/rounds/519da22a-…/` → `/management/appeals/78926df1-…/` → `/management/results/` | `26,50 + 25,50 → 26,00 → **86,67%**` ; raundlar o'rtachasi `64,50 → **86,00%**` ; e'tirozdan **jarima 2,00** ; `86,67×0,30 + 86,00×0,70 − 2,00 = **84,20**` (2-o'rin) |
| **B6** | Hakam topshirgandan keyin tuzata oladimi? | Yo'q — forma butunlay yo'qoladi; qayta ochishni faqat administrator, faqat sabab yozib qila oladi va bu jurnalga tushadi | `judge4` → `admin` | `/judge/assignments/7c556b49-…/` ; `/management/written-evaluations/assignments/823e512d-…/` | Hakamda: raqamlar faqat matn + *"Topshirilgan: 2026-08-07 16:39 … qulflanadi"*. Adminda: **"Baholashni qayta ochish (FR-WEV-004)"** (Reason majburiy) va **"Biriktirish tarixi"** |
| **B7** | Administrator ballni o'zi yozib qo'ya oladimi? | Ball yoziladigan **maydonning o'zi yo'q** — faqat sabab bilan jarima qo'shadi yoki qayta hisoblatadi | `admin` | `/management/results/` | Jadvaldagi hamma raqam oddiy matn. Sahifadagi **barcha** kiritish maydonlari: `csrfmiddlewaretoken`, `season`, `is_published`, `title_uz/ru/en` — bularning hammasi **mukofot** formasiga tegishli |
| **B8** | E'tiroz qanoatlantirilsa ball qanday o'zgaradi? | Qaror jarimaga aylanadi, jarima esa yakuniy balldan ko'rinadigan tarzda ayriladi | `admin` | `/management/appeals/78926df1-…/` → `/management/results/` → `/management/audit/c0880231-…/` | E'tirozda: holat **Qanoatlantirilgan**, *"Jarimalar (1): Qoidabuzarlik · 2,00 · Rule 8.4 … Faol: Ha"*. Auditda: **Keyin `{"points": "2", "team": "IDL-2026-V1047"}`** + sabab matni + `admin` |
| **B9** | Ikki jamoa teng ball to'plasa? | Uchta mexanik mezon — og'zaki, yozma, g'alabalar; uchalasi teng chiqsa tizim qaror qabul qilmaydi va ishni qo'mitaga qaytaradi | `admin` | `/management/results/` + `/management/seasons/…/` | Natijalarda alohida **"Teng ballda ustunlik"** ustuni (demoda hammasida "—"), mavsumda tartib matn bilan yozilgan |
| **B10** | Ikki hakam 28 va 18 qo'ysa, tizim ogohlantiradimi? | Hozircha yo'q — ikki ball shartsiz o'rtachalanadi, katta tafovutni administrator jadvaldan ko'radi; avtomatik signal keyingi versiya vazifasi | `admin` | `/management/written-evaluations/scores/` | Demoda eng katta farq atigi **1,00 ball** (28,00 vs 27,00) — "katta tafovut" misolining o'zi yo'q |
| **B11** | Qayta biriktirilgan hakamning eski bali hisobdan chiqadimi? | Yo'q — hozircha o'rtachada qolib ketadi; bu aniq kamchilik, bunday holat tashkilotchi tomonidan qo'lda tekshiriladi | `admin` | `/management/written-evaluations/` → `scores/` | `judge2 · **Qayta biriktirilgan** · Topshirilgan — 26,00` · `judge3 · Yakunlangan · 27,00` · `judge4 · Qoralama` → jadvalda **O'rtacha 26,50** |
| **B12** | Jamoa o'z ballining tarkibini ko'radimi? | Yakuniy ball, o'rin va ikkala foiz ko'rinadi; jarima esa alohida xabarnoma bilan yetkaziladi, natijalar sahifasida qator bo'lib chiqmaydi | `rep1` | `/team/results/` + `/notifications/` | `84,20 · 2-o'rin · 86,67 · 86,00`; **jarima qatori yo'q** (u faqat `/management/results/` da bor) |

**B11 va B10 — o'zingiz oching.** "Biz buni bilamiz, tuzatish ro'yxatida turibdi" deyish keyin fosh bo'lishdan ancha yaxshi. **26,50** raqami aynan shundan kelib chiqadi.

**B5 qo'shimchasi.** Xuddi shu zanjir XLSX bo'lib ham chiqadi: `/management/reports/` → "Ranking". ⚠️ Manzilni qo'lda termang — `/management/reports/ranking/` **404** beradi, to'g'risi `…/ranking.xlsx?season=…`. Ustun sarlavhalari inglizcha.

---

## 3.5 Muddat va fayllar

| # | Savol | Javob (1 jumla) | Hisob | Manzil | Ekranda nima |
|---|---|---|---|---|---|
| **M1** | Jamoa "men vaqtida yubordim" desa, dalilingiz nima? | Vaqtni jamoa emas, **server** qayd etadi — jamoaga qabul raqami va faylning SHA-256 nazorat summasi bilan xabar ketadi | `rep3` | `/team/memorandums/respondent/versions/` + `/notifications/` | `1 · 2026-08-07 16:39 (Asia/Tashkent) · IDL-2026-H3615-respondent-v1.pdf · 9cf7b890a58e… · Toza · Faol`; xabarnoma: *"…topshiriq raqami 1797C86B … 95 daqiqaga kechikdi — 3 ball jarima"* |
| **M2** | Jarimani kim qo'yadi, formula nima? | Formula bitta va hamma uchun bir xil — 60 daqiqagacha 1 ball, keyin har boshlangan soatga 2 balldan; hech kim qo'lda kiritmaydi | `rep3` → `admin` | `/team/memorandums/` ; `/management/memorandums/8b5a0b84-…/` | Jamoada: **"95 daqiqa kechikib topshirilgan — 3,00 ball jarima."** Adminda: `Kechikish daqiqalari **95** · Jarima **3,00** · Istisno: Yo'q` |
| **M3** | Bu jarima haqiqatan ballga ta'sir qiladimi? | Ha — o'rtachadan to'g'ridan-to'g'ri ayriladi va yakuniy o'ringa tushadi | `admin` | `/management/written-evaluations/scores/` | Javobgar: `20,00 − **3,00** = 17,00`; solishtirish uchun ustidagi Da'vogar qatorida jarima **0,00** |
| **M4** | Administrator jarimani "kelishilgan holda" pasaytira oladimi? | O'zgartira oladi, lekin **faqat yozma sabab bilan** — sababsiz tizim saqlamaydi, o'zgarish esa auditda oldin/keyin qiymati bilan qoladi | `admin` | `/management/memorandums/8b5a0b84-…/` | **"Jarimani qo'lda o'zgartirish (BR-PEN-002)"** + majburiy *Reason*; sababsiz yuborilsa: **"To'g'ri jarima ballari va sababni kiriting."**, jarima 3,00 bo'lib qoladi |
| **M5** | 24 soatdan keyin yuborsa, o'tib ketaveradimi? | 24 soatgacha jarima bilan qabul qilinadi; undan keyin tizim faylni **umuman olmaydi** va jamoani yozma bosqichdan chetlatadi | `rep3` | `/team/memorandums/respondent/upload/` | Forma tepasida: *"Muddatdan keyin ham cheklangan muhlat davomida yuklash mumkin, lekin ballingizga kechikish jarimasi qo'llaniladi. Muhlat tugagach topshirish yopiladi."* |
| **M6** | Muddat kunida serverimiz uzilib qolsa? | Muddat **bitta jamoa uchun emas, barcha tasdiqlangan jamoalar uchun birdan** uzaytiriladi, sabab majburiy, hammaga bir vaqtda bildirishnoma ketadi | `admin` | `/management/memorandums/deadline-extension/` | **"Uzilish rejimi: barcha uchun muddatni uzaytirish"** + FR-MEM-009 ogohlantirishi; maydonlar: Season · Deadline · New deadline · Reason. ⚠️ **Formani yubormang** |
| **M7** | 100 MB fayl yuborsam server yiqiladimi? | Har bir fayl uchun 20 MB — undan kattasini server qabul qilmaydi | `rep3` | `/team/memorandums/respondent/upload/` | **"Fayl 20 MB cheklovidan oshib ketdi: …"** |
| **M8** | `.exe` yoki arxiv yuborsa? | Memorandum faqat PDF + DOC/DOCX; talaba hujjatlarida bajariluvchi va skript fayllar 25 kengaytmali qora ro'yxat bilan taqiqlangan | `rep3` / `rep8` | `/team/memorandums/respondent/upload/` ; `/team/members/add/` | **"Fayl turiga ruxsat berilmagan: …exe"** · **"Bajariluvchi va skript fayllarga ruxsat berilmagan: guvohnoma.exe"** · **"'.zip' fayl turiga ruxsat berilmagan. Ruxsat etilganlari: .doc, .docx, .jpeg, .jpg, .pdf, .png"** |
| **M9** | Antivirus deysiz — qani, ko'rsating | Skan ustuni va mantiqi tayyor: skan "toza" demaguncha fayl faol versiyaga aylanmaydi; **lekin bu demo mashinasida antivirus xizmati o'chirilgan** | `rep3` / `admin` | `/team/memorandums/respondent/versions/` ; `/management/memorandums/?scan=infected` | Versiyalarda **"Skan — Toza"** ustuni; admin filtrida *Zararlangan* → **"Memorandumlar topilmadi."** |
| **M10** | Bir necha marta yuklash mumkinmi, qaysi versiya baholanadi? | Yangi versiya yuklanadi, eskisi **o'chirilmaydi — tarixda qoladi**, lekin hakamga faqat oxirgi faol versiya boradi | `rep2` → `judge4` | `/team/memorandums/claimant/versions/` ; `/files/assignments/dee08616-…/memorandum.pdf` | `2 · …-claimant-v2.pdf · Toza · **Faol**` va `1 · …-claimant-v1.pdf` (faol emas); hakamga tushadigan fayl — **`IDL-2026-J5379-claimant-v2.pdf`** |
| **M11** | Muddatlar qayerda e'lon qilinadi? | 11 muddat ochiq kalendarda sana va vaqt mintaqasi bilan turadi; **memorandum muddati texnik jihatdan majburiy** | loginsiz + `rep3` | `/calendar/` ; `/team/memorandums/` | *"Barcha vaqtlar Asia/Tashkent bo'yicha"*; `Javobgar memorandumi · Sesh, 20 Okt 2026 12:19`, har birida **"Qat'iy muddat"**; kabinetda jonli sanoq: *"1466,0 soat qoldi"* |

> ⚠️ **M2 bo'yicha oldindan ayting.** Demo bazada bu memorandumning **muddati 20-oktabr 2026**, topshirilgan sanasi esa **7-avgust 2026** — ya'ni ekrandagi "95 daqiqa" shu sanalardan kelib chiqmaydi, u demo ma'lumotga qo'lda yozilgan. Formulaning o'zi kod va o'tgan testlar bilan tasdiqlangan, lekin **shu konkret yozuvning sanalari o'zaro mos emas**.

> ⚠️ **M9 bo'yicha oldindan ayting.** Demo muhitida ClamAV konteyneri ishlamayapti va lokal sozlamada "javob bermasa o'tkazib yuborish" yoqilgan — ya'ni "Toza" qiymati demo ma'lumotdan kelgan. Ishlab chiqarish sozlamasida antivirus yoqiq va **"javob bermasa — o'tkazmaydi"** tamoyilida ishlaydi. Bazada zararlangan versiya yo'q, shuning uchun **"virusli fayl ushlanishini" jonli ko'rsatib bo'lmaydi**.

---

## 3.6 Og'zaki raund va taymer

| # | Savol | Javob (1 jumla) | Hisob | Manzil | Ekranda nima |
|---|---|---|---|---|---|
| **R1** | Noutbuk o'chsa, raund vaqti yo'qoladimi? | Taymer brauzerda emas, **serverda** yuradi — istalgan boshqa kompyuterda o'sha havolani ochib, vaqt to'xtagan joyidan davom ettiriladi | loginsiz (operator havolasi) | `/timer/<raund>/<token>/` | 4 ta segment (15/3/15/3 daq), tugmalar: Boshlanishi · Pauza · Davom ettirish · Tugatish · Qayta boshlash. **Pauza → F5 → Davom ettirish** da hisob aynan joyidan davom etadi (sahifa har 2 soniyada serverdan so'raydi) |
| **R2** | Aloqa uzilsa ekranda nima chiqadi? | Sahifa qizil chiziq bilan ogohlantiradi va har 2 soniyada o'zi qayta ulanadi; ulanish tiklanishi bilan vaqt serverdagi qiymatga tenglashadi | loginsiz | o'sha havola (F12 → Network → **Offline**) | **"Aloqa uzildi — qayta urinilmoqda…"** |
| **R3** | F12 dan taymerni cho'zib bo'ladimi? | Brauzerdagi raqam shunchaki ko'rsatkich — keyingi 2 soniyalik so'rovda server qiymatiga qaytib tushadi | loginsiz | o'sha havola + Console | Qo'lda `99:99` yozilsa, 2 soniyadan keyin asl qiymat qaytadi |
| **R4** | Havola loginsiz-ku, kimdir Telegramga tashlasa? | Havola 8 soatda o'ladi, yangisi berilishi bilan eskisi **shu zahoti** kuchini yo'qotadi, tokenning o'zi bazada saqlanmaydi (faqat SHA-256 xeshi) | loginsiz | `/timer/b8f741db-…/faketoken123/` | Qora fonda: **"Ruxsat berilmadi — Bu taymer havolasi yaroqsiz yoki muddati o'tgan. Tashkilotchilardan yangi havola so'rang."** (403) |
| **R5** | Havolani kim bera oladi, berilgani qayerda qoladi? | Faqat administrator, ekranda **bir marta**, va har berilishi auditga IP bilan tushadi | `admin` | `/management/rounds/rounds/b8f741db-…/` → `/management/audit/?action=rounds.operator_token_issued` | Yashil banner: *"Operator havolasi berildi — hoziroq nusxalab oling, u qayta ko'rsatilmaydi: …"*; auditda **Keyin `{"expires_at": …}` · IP 172.22.0.1** |
| **R6** | Operator taymerni nolga qaytarib qo'ysa? | Bosishdan oldin tasdiq so'raladi va amal operator ismi bilan taymer yozuviga qayd etiladi — **lekin bu yozuv hozircha hech bir sahifada ko'rsatilmaydi** | loginsiz | operator havolasi → qizil "Qayta boshlash" | Tasdiq oynasi: **"Ushbu segment taymeri qayta boshlansinmi? Barcha jarayon yo'qoladi."** |
| **R7** | Raundda necha hakam? Juft bo'lsa ovoz teng chiqadi-ku | Hakamlar soni bosqich darajasida belgilanadi va tizim **juft sonni qabul qilmaydi** | `admin` | `/management/rounds/` → "Yangi bosqich" formasiga *Judge count = 4* | Qizil banner: **"judge_count: Judge count per round must be odd (FR-RND-006)."** — bosqich yaratilmaydi (⚠️ xabar matni inglizcha) |
| **R8** | G'olibni mashina hal qiladimi? | Tizim faqat **taklif** qiladi, tasdiqni administrator bosadi; ballar teng chiqsa tizim qaror qabul qilmaydi | `admin` | `/management/rounds/rounds/519da22a-…/` + `/management/audit/?action=rounds.finalized` | *IDL-2026-V1047 o'rtachasi **64,50** · IDL-2026-J5379 **57,50** · **Taklif etilgan g'olib** · **Yakuniy g'olib***; auditda **Keyin `{"winner": …}`**, bajaruvchi `admin` |
| **R9** | Og'zaki bahoni qayta ochib bo'ladimi? | Yo'q — topshirilgach qat'iy yopiladi va **interfeys orqali qayta ochish umuman ko'zda tutilmagan**; bu holat nizomda alohida tartib talab qiladi | `judge1` + `admin` | `/judge/rounds/…/evaluate/…/` ; `/management/rounds/rounds/b8f741db-…/` | Hakamda ball kiritiladigan birorta maydon yo'q; admin sahifasida bloklar: Jadval · Hakamlar · Taymerlar · Operator havolasi · Ballar — **"qayta ochish" bloki yo'q** |
| **R10** | Jamoa o'z raundini va raqibini qanday biladi? | Har jamoa faqat **o'z** raundlarini ko'radi va raqib u yerda ham faqat shifr bilan turadi | `rep1` / `rep3` | `/team/schedule/` | *"Raqiblar faqat shifr orqali ko'rsatiladi."* · `rep1`: *#2 · Raqib **IDL-2026-J5379** · Seminar Room 214 · Natija **G'alaba*** |
| **R11** | Onlayn raund bo'lsa? Hisobot bormi? | Zal oflayn, onlayn yoki aralash bo'ladi — onlayn zalga videoaloqa havolasi biriktiriladi; barcha raundlar bir tugma bilan XLSX ga chiqadi | `admin` | `/management/rounds/venues/` ; `/management/reports/rounds.xlsx?season=f823df34-…` | *Online Chamber A — **Onlayn** — Havola*; XLSX ustunlari: Stage · Round # · Teams · Starts at · Venue · Status · Winner — **hisobotda ham jamoalar faqat shifr bilan** |

> ⚠️ **R1 uchun tayyorgarlik.** Demo bazadagi 8 ta taymerning hammasi "Tugadi" holatida — jonli *Start → Pauza → F5* ko'rsatish uchun avval **Qayta boshlash** bosish shart, u esa o'sha segmentning demo qiymatini o'chiradi. Qurbon qilish uchun eng arzon segment — **"Da'vogar — raddiya (3 daq)"**.

---

## 3.7 Xavfsizlik va nazorat

| # | Savol | Javob (1 jumla) | Hisob | Manzil | Ekranda nima |
|---|---|---|---|---|---|
| **X1** | Ma'lumot qayerda yotadi, chet elga chiqadimi? | Hammasi shu serverning o'zida; sahifa ochilganda brauzer birorta tashqi manzilga so'rov yubormaydi, hatto shriftlar ham saytning o'zidan yuklanadi | loginsiz | `/` → F12 → **Network** → sahifani yangilang | Ro'yxatdagi barcha so'rovlar faqat `localhost:8350`: `/static/css/app.css`, `/static/js/vendor/…`, lokal `.woff2` shriftlar |
| **X2** | Talabaning guvohnomasini kim ocha oladi? | Har bir fayl ruxsat tekshiruvidan o'tib beriladi — boshqa jamoa vakili ham, hakam ham 403 oladi | `rep3`, keyin `judge1` | `/files/members/ec38344d-…/student/` (o'ziniki) va `/files/members/0832b982-…/student/` (begona) | O'zinikida fayl tushadi (`student-document-Xolmatova.pdf`), begonasida — **"403 Forbidden"**; hakamda **ikkalasi ham 403** |
| **X3** | Rollar orasida haqiqiy chegara bormi, tugma yashirilganmi? | Chegara **serverda** — har sahifa kirishda rolni o'zi tekshiradi, tugma yashirish himoya hisoblanmaydi | `rep3` | `/judge/assignments/` · `/management/audit/` · `/management/` | Uchalasida ham bezaksiz **"403 Forbidden"** (135 baytlik server javobi) |
| **X4** | Administratorning ustida kim bor? | Administrator musobaqani boshqaradi, lekin universitetning rasmiy rekvizitlariga qo'l tekiza olmaydi — buni faqat superadministrator ochadi | `admin`, keyin `superadmin` | `/management/settings/` (ikkalasi bilan) | `admin` → **403**; `superadmin` → **"Sayt sozlamalari"**: contact_email, telegram/facebook/instagram/youtube, organizer_name va address — uch tilda |
| **X5** | Django'ning o'z admin paneli ochiq qolmaganmi? | Panel odatiy manzilda emas va unga hozir **hech kim** — administrator ham, superadministrator ham — kira olmaydi | `admin` | **`/django-admin/`** | *"You are authenticated as admin@moot.uz, but are not authorized to access this page."* (Django foydalanuvchini email manzili bilan ko'rsatadi — identifikator shu) ⚠️ **`/admin/` ni ochmang** |
| **X6** | Parol siyosati qanday, 2FA bormi? | Parol kamida 10 belgi va tizim keng tarqalgan parollarni rad etadi; **ikki bosqichli tasdiqlash hozircha yo'q** | loginsiz | `/register/team/` (parol sifatida `abc123`) | **"This password is too short. It must contain at least 10 characters."** + **"This password is too common."** (⚠️ inglizcha) |
| **X7** | Parolni ketma-ket terib topib bo'ladimi? | Yo'q — 5 ta noto'g'ri urinishdan keyin kirish 15 daqiqaga bloklanadi | loginsiz, **mavjud bo'lmagan email** bilan | `/accounts/login/` (`nonexistent@demo.moot.invalid` — mavjud bo'lmagan manzil) | **"Account locked: too many login attempts. Please try again later."** (HTTP 429) |
| **X7a** | Manzilni boshqa registrda yozib cheklovni chetlab o'tsa bo'ladimi? | Yo'q — urinishlar manzilning **yozilish registri bo'yicha emas, normallashtirilgan (kichik harf) shakli bo'yicha** hisoblanadi (`apps/accounts/auth_hooks.py`) | loginsiz, **mavjud bo'lmagan email** bilan | `/accounts/login/`: `nonexistent@demo.moot.invalid`, keyin `Nonexistent@Demo.Moot.Invalid`, keyin `NONEXISTENT@DEMO.MOOT.INVALID` — aralashtirib 5 marta | Beshinchi urinishdan keyin **bir xil blok**: registr o'zgargani hisobni yangilamaydi |
| **X8** | Jurnal yuritiladimi? Uni o'zgartirib bo'ladimi? | Har muhim amal auditga tushadi (hozir 1200 dan ortiq yozuv) va bu jurnalda tahrirlash ham, o'chirish ham **umuman ko'zda tutilmagan** | `admin` | `/management/audit/` → `/management/audit/c0880231-…/` | Ustunlar: Amal · Bajaruvchi · Obyekt · Vaqt · Sabab; yozuvda **Oldin/Keyin** JSON + sabab + bajaruvchi; sahifada **Tahrirlash/O'chirish tugmasi yo'q** |
| **X9** | Jurnalda IP bormi? | IP va brauzer yoziladi — lekin demo yozuvlari skript orqali yaratilgani uchun eski qatorlarda bo'sh; jonli bajarilgan amalda ikkalasi ham ko'rinadi | `admin` | `/management/audit/020d8010-a050-4d87-bdbb-d02d089a21bf/` (yoki eng yangi yozuv) | `rounds.operator_token_issued` · **IP manzil `172.22.0.1`** · **User agent** |
| **X10** | Audit **hamma narsani** yozadimi? | Musobaqa jarayoni to'liq yoziladi; sayt kontentidan sahifalar, savol-javob va sozlamalar yoziladi, **yangilik/hujjat/media tahriri esa hozircha yo'q** | `admin` | `/management/audit/` → "Obyekt turi" filtri; `?action=content.settings.update` | Filtrda 16 obyekt turi (Team, Memorandum, Penalty, Certificate…) — **NewsPost, FAQ, Document yo'q**; sozlama yozuvida `Oldin {"contact_email": ""}` → `Keyin {…}` |
| **X11** | Shaxsiy ma'lumotga rozilik olinadimi? "Meni o'chiring" desa? | Ariza formasida majburiy rozilik belgisi bor; mavsum arxivlanganda ma'lumot **o'chirilmaydi — faqat "faqat o'qish" holatiga o'tadi** | `rep8` | `/team/edit/` | Belgilangan katakcha: *"Jamoa va uning a'zolari ushbu tanlov maqsadida shaxsiy ma'lumotlarini qayta ishlashga rozilik berishini tasdiqlayman."* |
| **X12** | Robot bilan minglab so'rov yuborsa? | Cheklov bor (sertifikat tekshirish — 10 daqiqada 60 so'rov), **lekin ruscha/inglizcha manzil orqali chetlab o'tiladi** — bu bizga ma'lum, tuzatish ro'yxatida | loginsiz | `/certificates/verify/?code=…` | 61-so'rovdan boshlab: **"So'rovlar juda ko'p. Iltimos, keyinroq qayta urinib ko'ring."** (429). ⚠️ **Namoyishda sinamang** |
| **X13** | Foydalanuvchi parolini unutsa nima bo'ladi? | Endi **o'zi tiklaydi** — `/accounts/password/reset/` xat yuboradi; demo manzillar `.invalid` domenida bo'lgani uchun bu yerda ko'rsatib bo'lmaydi. Pochta qutisi o'lgan yoki xato yozilgan holat uchun **administrator ham tiklay oladi**, sabab ko'rsatib; parol bir marta ekranda chiqadi va hech qayerga (auditga ham, logga ham) saqlanmaydi | `admin` | `/management/users/` → foydalanuvchi → **Parolni tiklash** | Ro'yxat ustunlari: Ism · Email · Rol · Holat. Tiklash formasida **Sabab majburiy**; natija sahifasida vaqtinchalik parol **bir marta** (sahifa yangilansa yo'qoladi); auditda `user.password_reset` — sabab bor, parol yo'q. ⚠️ **Demo hisoblarning parolini tiklamang** — jadvaldagi parol ishlamay qoladi va barcha sessiyalari uziladi |
| **X13a** | Oddiy administrator superadministratorni "egallab" ololmaydimi? | Yo'q — administrator boshqa administrator yoki superadministratorning parolini tiklay ham, bloklay ham olmaydi; buni faqat superadministrator qiladi. O'z hisobiga ham ta'sir qila olmaydi. Tekshiruv **serverda**, tugmani yashirish bilan emas | `admin` | `/management/users/<superadmin id>/` | Kartochkada tugmalar ko'rinmaydi; formani qo'lda yuborishga urinilsa **403** |
| **X13b** | Soxta email bilan ochilgan hisobni nima qilamiz? | Hisob **bloklanadi** — o'chirilmaydi: kirish yopiladi, ma'lumot va tarix qoladi. Sabab majburiy, amal auditda `user.blocked` bo'lib turadi, foydalanuvchiga bildirishnoma ketadi | `admin` | `/management/users/` → foydalanuvchi → **Bloklash** | Sababsiz yuborilsa: **"A reason is required."**; blokdan chiqarilganda kirish urinishlari hisobi ham tozalanadi |

---

## 3.8 Sertifikat va portal

| # | Savol | Javob (1 jumla) | Hisob | Manzil | Ekranda nima |
|---|---|---|---|---|---|
| **S1** | Sertifikatni chet eldan tekshirib bo'ladimi? Soxta qog'oz-chi? | Tekshirish sahifasi ochiq va loginsiz ishlaydi; soxta raqam "topilmadi" beradi, ko'chirilgan haqiqiy raqam esa **boshqa odamning ismini** chiqarib qo'yadi | loginsiz | `/certificates/verify/?code=IDL-2026-C00001`, keyin `?code=SOXTA123` | Yashil: **"Sertifikat haqiqiy · Egasi: Westminster Codebreakers · Mukofot: Tanlov g'olibi · Berilgan: 07 Avg 2026"**; keyin qizil: **"Topilmadi"** |
| **S2** | Tekshiruv ball va o'rinni ham ko'rsatadimi? | Yo'q — faqat zarur minimum: egasi, toifasi, mukofot nomi, mavsum va sana | loginsiz | o'sha sahifa + `/results/` | Tekshiruvda 5 qator; ball `/results/` da bor (**84,40**), tekshiruv sahifasida yo'q |
| **S3** | PDF fayllar ochiq papkada yotibdimi? | Sertifikat fayllari ochiq `/media/` da emas — alohida yopiq omborda va faqat 32 belgili tekshirish kodi bilan beriladi | loginsiz | `/media/certificates/2026/IDL-2026-C00001.pdf` → **404**; `/certificates/download/IDL-2026-C00001/` → **404**; `/certificates/download/1e3f7e82b02a052cd3c4e0df6da43c44/` → **200** | Ikkita "Page not found", uchinchisida PDF tushadi — **hech narsa chiqmasligining o'zi javob** |
| **S4** | Xato sertifikat berilsa, qaytarib ola olamizmi? | Ha — **sabab ko'rsatib** bekor qilinadi, shundan keyin tekshirish sahifasi uni "bekor qilingan" deb ko'rsatadi va PDF berilmaydi | `admin` | `/management/certificates/` | Har qatorda "Bekor qilish" + majburiy *Sabab*; sababsiz yuborilsa: **"Sertifikatni bekor qilish uchun sabab ko'rsatilishi shart."** |
| **S5** | Ishtirokchi sertifikatini qayerdan oladi? | Shaxsiy kabinetda, natijalari yonida — va har kim faqat **o'zinikini** ko'radi | `rep4` / `rep1` / `rep3` | `/team/results/` | *Sertifikatlar · G'olib/Mukofot — Tanlov g'olibi · **IDL-2026-C00001** · berilgan 2026-08-07 · Yuklab olish*; boshqa jamoaning sertifikati ko'rinmaydi |
| **S6** | Sertifikatni kim yaratadi, dizaynini o'zimiz o'zgartira olamizmi? | Administrator bittalab yoki butun mavsumga ommaviy yaratadi; dizayn boshqaruv panelidagi shablon orqali o'zgaradi va saqlashdan oldin PDF ko'rinishi tekshiriladi | `admin` | `/management/certificates/generate/` ; `/management/certificates/templates/` | Maydonlar: Season · Recipient type · Name · Team · Award · Template; shablonlar sahifasida **"PDF ni ko'rish"** tugmasi |
| **S7** | Chet ellik ishtirokchi uchun sayt to'liq inglizchami? | Menyu emas, **kontentning o'zi** uch tilda — yangilik matni, FAQ javobi, hujjat nomi va altbilim ham | loginsiz | `/en/news/` · `/ru/news/` · `/en/faq/` · `/ru/results/` · `/en/rules/` | *"Written Memorandum Submission Window Closes Next Week"* / *"Приём письменных меморандумов завершается…"*; altbilim: uz "Toshkent davlat yuridik universiteti" → en "Tashkent State University of Law" |
| **S8** | Tarjimani unutib qo'ysak, sahifa bo'sh chiqadimi? | Yo'q — to'ldirilmagan til **o'zbekchaga tushadi**; qaysi til to'ldirilgani panelda bir qarashda ko'rinadi | `admin` | `/management/faq/` ; `/management/pages/` | Har qatorda **"Tillar"** ustuni: `UZ | RU | EN` |
| **S9** | Yangilikni kim qo'yadi, dasturchi kerakmi? | Administratorning o'zi uch tilda yozadi; **qoralama va rejalashtirilgan yangilik saytda umuman ko'rinmaydi** | `admin`, keyin loginsiz | `/management/news/` ; `/news/post-competition-survey-draft-2026/` | Panelda: Qoralama · Rejalashtirilgan (6-Sen 2026) · E'lon qilingan; qoralama havolasi **hatto admin sessiyasida ham 404** |
| **S10** | Nizomning qaysi versiyasi amal qiladi, kim yuklaydi? | Rasmiy hujjatlar ochiq sahifada versiya raqami va e'lon sanasi bilan turadi, ularni administrator panelidan yuklaydi | loginsiz + `admin` | `/rules/` ; `/documents/` ; `/management/documents/` | *"IDL Moot Nizomi — **1.0-versiya · 19 May 2026**"*, *"Tanlov qoidalari — 2.0-versiya"*; panelda **Ochiq/Yopiq** ustuni |

> ⚠️ **S3 bo'yicha halol qism — o'zingiz ayting.** Tekshirish sahifasi **seriya raqamini ham qabul qiladi**, va natijada "PDF yuklab olish" tugmasining havolasida maxfiy kod ochiq ko'rinadi. Seriya raqamlari ketma-ket bo'lgani uchun ularni terib chiqish nazariy jihatdan mumkin; yagona to'siq — X12 dagi so'rov cheklovi. Aytiladigan jumla: *"Sertifikat allaqachon ommaviy hujjat, lekin ketma-ket raqamlarni terib chiqishga qarshi qo'shimcha chora ro'yxatimizda turibdi."*

> ⚠️ **S10 bo'yicha ikkita eslatma.** (1) Demo hujjat fayllari 79–107 baytlik bo'sh stublar — **"Yuklab olish"ni bosmang**, sahifa tuzilishini ko'rsating. (2) "Yopiq" bayrog'i hujjatni faqat **ro'yxatdan** yashiradi, faylning o'zi ochiq `/media/` da qoladi. Sertifikat va memorandumdan farqi shu: ular butunlay boshqa, yopiq omborda (S3).

---

## 3.9 Salbiy namoyishlar — nimadir **ishlamasligini** ko'rsatish

Bu qism eng ishonarli qismi: "ha, bunday qilib bo'lmaydi" degan gapni ekranda isbotlaydi. Har biri 15–30 soniya.

| # | Kim | Nima qilinadi | Ekranda nima | Kod |
|---|---|---|---|---|
| **N1** | `rep3` | `/team/memorandums/respondent/upload/` ga **`Digital_Themis_final.pdf`** ni yuklashga urinish | **"Fayl nomida shifringiz IDL-2026-H3615 bo'lishi shart"**; keyin `IDL-2026-H3615-Digital-Themis.pdf` → **"…OTM nomini oshkor qilmasligi kerak ("digital")"** — bazaga hech narsa yozilmaydi | 200 (xato bilan) |
| **N2** | `judge1` | Boshqa hakamga biriktirilgan faylni qo'lda so'rash: `/files/assignments/823e512d-…/memorandum.pdf` | Oq sahifada **"403 Forbidden"**. Qo'shimcha: o'zi baholayotgan memorandumni **jamoa marshruti** orqali so'rasa ham (`/files/memorandums/1797c86b-…/pdf/`) — **403**; o'sha havola egasi `rep3` uchun — **200** | 403 / 200 |
| **N3** | `admin` | `/management/written-evaluations/assignments/181d21d1-2ee5-4415-96ed-6263babe1ade/` → "Qayta biriktirish (FR-ASG-003)" da **`judge1`** ni tanlash | Qizil xato: **"Yangi hakamda ushbu jamoa bilan e'lon qilingan manfaatlar to'qnashuvi bor."** — biriktirma o'zgarmaydi. ⚠️ **Faqat `judge1` ni tanlang**, boshqasi tanlansa amal haqiqatan bajariladi | 302 → 200 |
| **N4** | loginsiz | Eski yoki soxta taymer havolasi: `/timer/b8f741db-…/faketoken123/` | Qora fonda: **"Ruxsat berilmadi — Bu taymer havolasi yaroqsiz yoki muddati o'tgan."** Yangi havola berilgan zahoti eskisi ham shu javobni beradi | 403 |
| **N5** | loginsiz | Sertifikat faylini seriya raqami bilan olishga urinish: `/certificates/download/IDL-2026-C00001/`, keyin `/media/certificates/2026/IDL-2026-C00001.pdf` | Ikkalasida ham **"Page not found"** — fayl ochiq papkada umuman yo'q | 404 / 404 |
| **N6** | `admin` → `superadmin` | Xuddi bitta manzilni ikki hisob bilan ochish: `/management/settings/` | `admin` → **403**; `superadmin` → **"Sayt sozlamalari"** ochiladi. Rol chegarasi bitta ekranda ko'rinadi | 403 / 200 |
| **N7** | `admin` | Sababsiz amal bajarishga urinish: jarimani o'zgartirish (`/management/memorandums/8b5a0b84-…/`) yoki baholashni qayta ochish | **"To'g'ri jarima ballari va sababni kiriting."** / **"Baholashni qayta ochish uchun sabab ko'rsatilishi shart."** — ma'lumot o'zgarmaydi | 302 + xato |
| **N8** | loginsiz | Qoralama yangilikning manzilini terish: `/news/post-competition-survey-draft-2026/` | **404** — hatto administrator sessiyasida ham. E'lon qilinmagan matn saytda yo'q | 404 |

---

## 3.10 Javob bera olmaydigan savollar — halol matn bilan

Bu ro'yxatdagi narsalarga **"ha, bor"** deb javob bermang. To'g'ri javob matni o'ng ustunda.

| Savol | Halol javob |
|---|---|
| "Ma'lumot yo'qolsa, necha daqiqada tiklaysiz?" | *"Zaxira skripti va tiklash tartibi yozilgan — kunlik nusxa 30 kun, haftalik 182 kun saqlanadi. Lekin **tiklash vaqti hali o'lchanmagan** — u birinchi choraklik sinov mashqida aniqlanadi. Bu demo mashinasida nusxa jadvalga ham qo'yilmagan, nusxalar shifrlanmagan va o'sha serverning o'zida turadi — ishga tushirishdan oldin yopiladigan ro'yxatda."* |
| "Ikki bosqichli tasdiqlash bormi?" | *"Hozircha yo'q. Parol siyosati bor (kamida 10 belgi, keng tarqalgan parollar rad etiladi, 5 urinishdan keyin 15 daqiqa blok), 2FA esa keyingi bosqichda administrator hisoblari uchun qo'shiladi."* |
| "Muddat o'tsa ro'yxatdan o'tish avtomatik yopiladimi?" | *"Yo'q. Muddat kalendarda e'lon qilinadi va **memorandum uchun texnik jihatdan majburiy**; ro'yxatdan o'tish va e'tiroz muddatlariga esa hozircha faqat ogohlantirish qo'yilgan, texnik to'siq yo'q — buni ishga tushirishdan oldin yopish ro'yxatda turibdi."* |
| "Sun'iy intellektdan foydalanish deklaratsiyasi majburiymi?" | *"Model bor, lekin memorandum topshirishda hozircha talab qilinmaydi va demo bazada bironta deklaratsiya yo'q."* |
| "Yashirilgan manfaatlar to'qnashuvini tizim topadimi?" | *"Yo'q. Tizim faqat **e'lon qilingan** to'qnashuvni biladi va u berilgan zahoti algoritmga kiradi — hatto tasdiqlanishini ham kutmaydi. Lekin deklaratsiya to'ldirishni majburiy qiladigan to'siq yo'q: hozir 8 hakamdan 6 tasi to'ldirmagan. Buni nizomda hakam anketasining shartiga aylantirish kerak."* |
| "Antivirusni ko'rsating" | *"Mexanizm bor va 'toza' demaguncha fayl hakamga bormaydi, lekin **bu demo mashinasida antivirus xizmati o'chirilgan**; ishlab chiqarish sozlamasida yoqiq va 'javob bermasa — o'tkazmaydi' tamoyilida ishlaydi. Ushlangan virusli faylni ko'rsata olmaymiz — bazada bunday fayl yo'q."* |
| "Ikki hakamning bali juda farq qilsa tizim ogohlantiradimi? Uchinchi hakam chaqiriladimi?" | *"Hozircha yo'q — ikki ball shartsiz o'rtachalanadi. Agar nizom uchinchi hakamni talab qilsa, bu texnik talab sifatida qo'shiladi."* |
| "Qayta biriktirilgan hakamning bali chiqib ketadimi?" | *"Yo'q, hozircha o'rtachada qolib ketadi (26,50 raqami aynan shundan). Bunday holatni tashkilotchi qo'lda tekshiradi; tuzatish ro'yxatda."* |
| "Og'zaki bahoni administrator qayta ocha oladimi?" | *"Yo'q. Bu faqat yozma baholash uchun bor; og'zaki baho topshirilgach qat'iy yopiladi va bu holat nizomda alohida tartib talab qiladi."* |
| "Taymerdagi har bir amal jurnalda ko'rinadimi?" | *"Reset va start iz qoldiradi, lekin bu iz hozircha faqat bazada — umumiy audit jurnalida taymer amallari ko'rsatilmaydi. Ekranga chiqarish keyingi bosqich vazifasi. Operator ismini kiritadigan forma ham hali yo'q."* |
| "Faylni kim yuklab olganini ko'rsata olasizmi?" | *"Yo'q — ruxsat tekshiriladi, lekin **yuklab olish amali jurnalga yozilmaydi**."* |
| "Audit hamma narsani yozadimi?" | *"Musobaqa jarayoni to'liq yoziladi; sayt kontentidan sahifalar, savol-javob va rasmiy rekvizitlar yoziladi, **yangilik/hujjat/media tahriri esa hozircha yo'q**."* |
| "QR kodni telefon bilan skanerlaymizmi?" | *"QR kod PDF ichida bor va to'g'ri tekshirish kodini olib yuradi, lekin demo sertifikatlarida manzil domensiz — QR haqiqiy domen chiqarilgandan keyin ishlaydi."* |
| "Odam 'meni o'chiring' desa?" | *"Rozilik ariza formasida majburiy olinadi. Mavsum arxivlanganda ma'lumot **o'chirilmaydi — faqat 'faqat o'qish' holatiga o'tadi**; avtomatik o'chirish yoki anonimlashtirish funksiyasi hozircha yo'q."* |
| "So'rov cheklovi hamma joyda ishlaydimi?" | *"Cheklov bor, lekin **ruscha va inglizcha manzil orqali chetlab o'tiladi** — biz buni bilamiz, tuzatish bir qatorlik va ro'yxatda turibdi."* |

### Demoda **ekranda ko'rsatib bo'lmaydigan** holatlar (faqat gapiriladi)

Teng ball holati · diskvalifikatsiya qilingan jamoa · anonimlik bo'yicha belgilangan memorandum · bekor qilingan sertifikat · qayta ochilgan baholash varaqasi · bo'sh qolgan tarjima · tahrirlanadigan og'zaki baholash varaqasi · natijani e'lon qilish tasdiq belgisi (mavsum allaqachon "E'lon qilingan" bosqichida).

### Hech qachon aytilmaydigan jumlalar

❌ "Hujjat **matnini** ham tizim tekshiradi" (faqat fayl xossalari) · ❌ "Hakam bayroq qo'ysa memorandum avtomatik belgilanadi" · ❌ "Yashirilgan konfliktni tizim topadi" · ❌ "Qayta biriktirilgan hakamning bali avtomatik chiqib ketadi" · ❌ "Jamoa o'z natijalar sahifasida jarimani ko'radi" · ❌ "Og'zaki bahoni admin qayta ocha oladi" · ❌ "Taymerning har bir amali audit jurnalida ko'rinadi" · ❌ "Har bir amal auditga tushadi" (kontent bo'limi uchun noto'g'ri) · ❌ "Muddat o'tsa ro'yxatdan o'tish yopiladi" · ❌ "Email tasdiqlanmasa tizimga kira olmaydi" (kira oladi, faqat ariza **topshira** olmaydi) · ❌ "Administrator foydalanuvchining email manzilini o'zgartira oladi" (faqat "tasdiqlangan" deb belgilaydi — manzilning o'zini faqat egasi o'zgartiradi) · ❌ "Xat matni jurnalda saqlanadi" (`EmailLog` da `body` ustuni yo'q, TZ §21).

---

## 3.11 Uchta tayyor ketma-ketlik (vaqt qisqa bo'lsa)

| Mavzu | Ketma-ketlik | Vaqt |
|---|---|---|
| **Anonimlik** | `rep3` → yuklashda qizil xato (**N1**) → `judge1` → `/judge/assignments/` da faqat shifrlar (**A1**) → PDF nomi `IDL-2026-H3615-respondent-v1.pdf` (**A2**) → `/judge/conflicts/` TDYU, biriktirmalar orasida `V1047` **yo'q** (**A5**) → `admin` → qaytarib berishga urinish **rad etiladi** (**N3**) | ~3 daq |
| **Ball zanjiri** | `/management/written-evaluations/scores/` → `/management/rounds/rounds/519da22a-…/` → `/management/appeals/78926df1-…/` → `/management/results/` → `/management/audit/c0880231-…/` — **bitta raqamning butun tarixi** (**B5 · B8**) | ~4 daq |
| **Taymer va iz** | `admin` → "Operator havolasini berish" (banner, nusxalang) → inkognitoda ochish (menyu yo'q, jamoalar shifr bilan) → Qayta boshlash → Boshlanishi → Pauza → **F5** → Davom ettirish → **eski havola 403** (**N4**) → `/management/audit/` da eng yangi yozuv, **IP ko'rinadi** (**R5 · X9**) | ~2 daq |

---

# Ilova A — nima haqiqiy, nima demo artefakti

Sahifalarni ko'rganda chalkashtirmaslik uchun:

| Ko'rasiz | Haqiqat |
|---|---|
| Memorandum fayllari bo'sh (4 bayt) | Demo stub. Haqiqiy tizimda PDF yuklanadi |
| Demo hisoblarning email manzillari ketma-ket va bir naqshda (`rep0001@demo.moot.invalid` kabi) | Seed ma'lumoti shunday yaratilgan, ataylab hech qachon hal bo'lmaydigan `.invalid` domenda (RFC 2606); haqiqiy tizimda har kim o'z manzilini kiritadi |
| Taymer havolalari muddati tugagan | Normal — muddati 8 soat, demo esa avvalroq yaratilgan |
| Muqova rasmlari | Wikimedia Commons'dan olingan vaqtinchalik rasmlar; ishga tushirishdan oldin universitetning o'z suratlariga almashtiriladi |
| Superadministrator hisobi | Shu hujjat uchun qo'lda yaratildi; demo ma'lumotda mavjud emas edi |

# Ilova B — hujjatda ataylab yozilmagan narsalar

Ba'zi savollarga hozircha aniq javob yo'q. Rahbariyat so'rasa, "aniqlanmagan"
deyish — noto'g'ri raqam aytishdan yaxshiroq:

- **Ma'lumotni tiklash necha daqiqada bajariladi.** Zaxira nusxa kunlik olinadi
  (30 kun saqlanadi) va haftalik (182 kun). Tiklash tartibi yozilgan, lekin
  **necha daqiqada bajarilishi hali o'lchanmagan** — birinchi sinov mashqida
  aniqlanadi.
- **Ro'yxatdan o'tish muddati tugagach avtomatik yopiladimi.** Hozir sahifada
  ogohlantirish chiqadi, lekin **texnik to'siq qo'yilmagan**.
- **Sun'iy intellektdan foydalanish deklaratsiyasi majburiymi.** Model bor,
  lekin memorandum topshirishda **talab qilinmaydi**.
- **Audit hamma narsani yozadimi.** Musobaqa jarayoni to'liq yoziladi, lekin
  **sayt kontentini tahrirlash hozircha auditga tushmaydi**.
- **Email manzili tasdiqlanadimi.** Ha (FR-AUTH-002) — ro'yxatdan o'tganda
  tasdiqlash havolasi bilan xat navbatga qo'yiladi. Lekin bu **kirishni**
  emas, faqat **ariza topshirishni** to'sadi: tasdiqlanmagan hisob kabinetga
  kira oladi va arizani to'ldira oladi, `require_verified_email` faqat
  `/team/submit/` va `/judge/submit/` bosqichida ishlaydi. Pochta qutisi
  o'lgan yoki manzil xato yozilgan holat uchun ikkita chiqish yo'li bor:
  odam o'zi kabinetdan manzilni tuzatadi, yoki administrator uni
  `/management/users/<pk>/verify-email/` orqali sabab ko'rsatib
  tasdiqlangan deb belgilaydi. Qabul qilingan xavflar:
  `docs/tz-chetlashish.md` §9.
- **Foydalanuvchi platformaga kirmasa xabardor bo'ladimi.** Endi **ha** —
  `notify_user()` har hodisada BITTA chaqiruvda kabinet yozuvini ham, xatni
  ham yaratadi (dual-kanal, CLAUDE.md). Pochta loyihadan bitta eshik orqali
  chiqadi — `apps/notifications/email.py`; boshqa joyda `django.core.mail`
  ishlatilishi regressiya testi bilan taqiqlangan. Muddatlar bundan tashqari
  ochiq kalendarda ham e'lon qilinadi.
- **"Raund jadvali e'lon qilindi" va "sertifikat tayyor" xabarlari
  yuboriladimi.** Hozircha **yo'q** — ikkalasi ham TZ FR-NOT-001 da bor,
  lekin bugun `notify_user()` ularning birortasida ham chaqirilmaydi
  (`apps/oral_rounds/services.py`, `apps/certificates/services.py`). Bu FR-NOT-001
  ning "Qisman" deb belgilangan qamrovining bir qismi
  (`docs/tz-chetlashish.md` §3) va tuzatish ro'yxatida turibdi.

# Ilova C — keyingi o'qish

| Savol | Fayl |
|---|---|
| Jamoa nima qiladi, qadamma-qadam | `docs/team-guide.md` |
| Hakam nima qiladi | `docs/judge-guide.md` |
| Administrator mavsum davomida nima qiladi | `docs/admin-guide.md` |
| Barcha formulalar, ishlangan misollar bilan | `docs/business-formulas.md` |
| Qaysi manzil qaysi rolga ochiq | `docs/url-map.md` |
| Uch tillilik qanday ishlaydi | `docs/i18n.md` |
| Zaxira nusxa va tiklash | `docs/backup-restore.md` |
| Har rol ostida o'zim sinab ko'rishim | `docs/rollar-boyicha-sinov.md` |
| Serverga o'rnatish | `docs/deploy.md` |
| Texnik topshiriqdan qaysi bandlarda chetlashdik va nega | `docs/tz-chetlashish.md` |
