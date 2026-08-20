# Tanishuv — International Digital Law Moot platformasi

> **Kimga.** Loyihani birinchi marta ochayotgan tashkilot xodimiga. Dasturchi
> bo'lish shart emas — bu yerda kod o'qilmaydi.
>
> **Qancha vaqt.** 1-qism o'qishga ~15 daqiqa. 2-qism — kompyuter oldida
> ~60–90 daqiqa.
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

**Hisoblar** — hammasining paroli bir xil: `MootDemo2026!`

| Rol | Email | Nima uchun foydali |
|---|---|---|
| Jamoa | `rep8@idlmoot.uz` | `draft` holat — hamma narsa tahrirlanadi |
| Jamoa | `rep3@idlmoot.uz` | kechikish jarimasi 3 ball ko'rinadi |
| Jamoa | `rep1@idlmoot.uz` | to'liq yo'l: memorandum + natija + jarima |
| Hakam | `judge1@idlmoot.uz` | tasdiqlangan manfaatlar to'qnashuvi bor |
| Hakam | `judge4@idlmoot.uz` | tahrirlanadigan baholash varaqasi bor |
| Administrator | `admin@idlmoot.uz` | butun boshqaruv paneli |
| Superadministrator | `superadmin@idlmoot.uz` | qo'shimcha: sayt sozlamalari |

**Uchta ogohlantirish — boshlashdan oldin o'qing:**

1. **Kabinetga menyudan havola yo'q.** Kirgandan keyin bosh sahifaga tushasiz.
   `/team/` va `/judge/` ni **manzil satriga qo'lda** yozish kerak. Ichki
   sahifalar (`/team/memorandums/`, `/team/results/` …) ham shunday.
2. **5 marta noto'g'ri parol → 15 daqiqa blok.** Parolni ehtiyot bo'lib kiriting.
3. **Taymer operator havolalari 2026-08-14 da muddati tugagan.** 6-bosqichda
   yangisini o'zingiz olasiz.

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

**Kim:** `rep8@idlmoot.uz` · **Manzil:** `/accounts/login/` → keyin qo'lda `/team/`

Kabinetdagi bosqichlar ro'yxatini ko'ring. **A'zolar** bo'limiga kiring.

**Sinab ko'ring:** a'zolardan bittasini o'chirib, arizani topshirmoqchi bo'ling.

**Nima bo'ladi:** *"kamida 2 a'zo"* xatosi chiqadi va ariza topshirilmaydi.

**Nega muhim:** bu qoida brauzerda emas, **serverda** tekshiriladi. Jamoada
2–4 a'zo, ko'pi bilan 1 murabbiy bo'lishi kerak; bitta oliy ta'lim
muassasasidan odatda 1 ta jamoa qatnashadi.

---

## 4-bosqich · Jamoa o'rindig'i: memorandum va jarima

**Kim:** `rep3@idlmoot.uz` · **Manzil:** `/team/` → qo'lda `/team/memorandums/`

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

**Kim:** `judge1@idlmoot.uz` · **Manzil:** `/judge/` → `/judge/conflicts/` →
`/judge/assignments/`

Avval manfaatlar to'qnashuvi deklaratsiyasini, keyin biriktirmalar ro'yxatidan
bittasini oching.

**Nimaga e'tibor bering:** **hech qayerda jamoa nomi yoki universitet nomi
yo'q.** Konflikt e'lon qilinadigan formada ham jamoalar faqat shifr bilan
ro'yxatlangan. Bu — 1.5-bo'limdagi 1-g'oyaning amaldagi ko'rinishi.

Topshirilgan baholash varaqasi **faqat o'qish uchun** ochiladi. Tahrirlanadigan
varaqani ko'rmoqchi bo'lsangiz, `judge4@idlmoot.uz` bilan kiring.

---

## 6-bosqich · Administrator o'rindig'i: operator havolasi

**Kim:** `admin@idlmoot.uz`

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

**Kim:** `admin@idlmoot.uz`

| Manzil | Nima qilasiz | Nima ko'rasiz |
|---|---|---|
| `/management/results/` | Natijalar jadvalini oching | 30/70 hisobi ustunlar bilan yoyilgan |
| `/management/audit/` | `certificate.issued` bo'yicha filtrlang | 1205 yozuv; har birida kim/qachon/qaysi IP/oldingi va keyingi qiymat. **Tahrirlash va o'chirish tugmasi yo'q** |
| `/management/reports/` | Mavsumni tanlang → **Reyting** ni XLSX qilib yuklang | 9 xil hisobot; mavsum tanlanmasa xato qaytadi |

---

## 9-bosqich (ixtiyoriy) · Superadministrator

**Kim:** `superadmin@idlmoot.uz` · **Manzil:** `/management/settings/`

Bu yerda tashkilotchi nomi, rasmiy email, manzil va ijtimoiy tarmoq havolalari
turadi — uch tilda.

**Sinab ko'ring:** emailni o'zgartiring va saqlang, keyin `/contact/` va
istalgan sahifaning altbilimiga qarang — darhol yangilangan bo'ladi.

**Keyin `admin@idlmoot.uz` bilan kirib** xuddi shu manzilni ochib ko'ring —
**403** olasiz. Rol chegarasi shu yerda ko'rinadi.

---

# Ilova A — nima haqiqiy, nima demo artefakti

Sahifalarni ko'rganda chalkashtirmaslik uchun:

| Ko'rasiz | Haqiqat |
|---|---|
| Memorandum fayllari bo'sh (4 bayt) | Demo stub. Haqiqiy tizimda PDF yuklanadi |
| `/management/emails/` da 616 ta xat "navbatda" turibdi | Demo ma'lumot yaratilish tartibidan kelib chiqqan artefakt, nosozlik emas |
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
| Serverga o'rnatish | `docs/deploy.md` |
