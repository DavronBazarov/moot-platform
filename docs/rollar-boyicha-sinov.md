# Rollar bo'yicha to'liq sinov — mavsumni noldan qurish

> **Bu nima.** Platformani har bir rol ostiga navbat bilan kirib sinab ko'rish
> uchun qo'llanma. Mavsumni **noldan** yaratasiz va uni sertifikatgacha olib
> borasiz — shunda qaysi ma'lumot qayerga tegishli ekani o'z-o'zidan
> tushunarli bo'ladi.
>
> **Hech narsani o'ylab topmaysiz** — har bir maydon uchun tayyor qiymat
> berilgan, ko'chirib qo'yasiz. Hamma qiymat [Ilova A](#ilova-a--mock-malumot-katalogi) da ham jamlangan.
>
> **Qancha vaqt.** To'liq sikl ~2–3 soat. Bir o'tirishda tugatish shart emas —
> istalgan joyda to'xtab, keyin davom etasiz.
>
> **Nima kerak.** Faqat brauzer. Har bir manzil va qiymat shu yerda.

> ⚠️ **Boshlashdan oldin bilib qo'ying.** Yangi mavsumni «joriy» qilganingizda
> ochiq sayt (`/`, `/calendar/`, `/results/`) tugagan 2026 demo mavsumini
> emas, sizning yangi bo'sh 2027 mavsumingizni ko'rsata boshlaydi. Bu
> normal — siz uni to'ldirasiz. Eski holatga qaytarish
> [Ilova C](#ilova-c--qayta-boshlash-va-eski-holatga-qaytish) da.

---

## Qism 0 — Tayyorgarlik

### 0.1 Saytga ulanish

Ofis tarmog'idan tashqarida bo'lsangiz, avval tunnel oching va uni **ochiq
qoldiring**:

```bash
ssh -p 62250 -N -L 8350:127.0.0.1:8350 dev1@195.158.6.58
```

Sayt: **`http://localhost:8350`**

### 0.2 Brauzer profillari

Bir brauzerda bir vaqtda **bitta** sessiya bo'ladi. Siz esa 4 xil rol bilan
ishlaysiz. Shuning uchun:

| Oyna | Kim uchun |
|---|---|
| Oddiy oyna | Administrator / Superadministrator |
| Inkognito oyna | Jamoa vakili |
| Ikkinchi brauzer (Safari/Firefox) | Hakam |
| Yana bitta inkognito | Taymer operatori (loginsiz) |

Chalkashmaslikning eng oson yo'li: **rolni almashtirganda avval chiqing**
(`/accounts/logout/`).

### 0.3 Mavjud hisoblar

| Rol | Email | Parol |
|---|---|---|
| Superadministrator | `superadmin@moot.uz` | `MootAdmin2026!` |
| Administrator | `admin@moot.uz` | `MootAdmin2026!` |

Kirish **email manzili** bilan. Katta-kichik harfni aralashtirib yozsangiz
ham farqi yo'q — `Admin@Moot.Uz` va `admin@moot.uz` bitta hisobga olib
boradi, chunki manzil bazada doim kichik harfda saqlanadi.

### 0.4 Yuklash uchun fayllar

Memorandum yuklashda **haqiqiy** PDF va DOCX kerak. Repoda tayyori bor —
iMac'ga tushiring:

```bash
scp -P 62250 'dev1@195.158.6.58:/home/dev1/moot-platform/docs/namunalar/namuna-*' ~/Downloads/
```

Nega kerak: platforma yuklangan faylning **ichki metadatasini** o'qib,
u yerda jamoa yoki universitet nomi bor-yo'qligini tekshiradi. Bo'sh yoki
buzuq fayl o'qilmaydi va memorandum «tekshiruvda» holatida qotib qoladi —
hakamgacha bormaydi.

Talaba hujjati, hakam CV'si kabi joylarga **istalgan** PDF/JPG/PNG bo'ladi.

### 0.5 Ikkita ogohlantirish

**Kirgandan keyin kabinetga tushmaysiz.** Sayt sizni bosh sahifaga olib
boradi. `/team/` va `/judge/` manzillarini **qo'lda terasiz**. Bu hujjatda
har safar to'liq manzil yozilgan.

**5 marta noto'g'ri parol → 15 daqiqa blok.** Parolni ehtiyot bo'lib kiriting.

---

## Qism 1 — Superadministrator: mavsumni yaratish

**Kim:** `superadmin@moot.uz` / `MootAdmin2026!`

### 1.1 Mavsum

**Manzil:** `http://localhost:8350/management/seasons/create/`

```
Name          International Digital Law Moot 2027
Year          2027
Slug          (bo'sh qoldiring — nomdan o'zi yasaladi)
Description   Sinov mavsumi — platformani o'rganish uchun.
Timezone      Asia/Tashkent          (o'zgartirmang)
Language      en                     (o'zgartirmang)
Status        Registration Open
Starts at     2027-01-15 09:00
Ends at       2027-12-20 18:00
Is current    ☑ belgilang
```

**Nima bo'ladi:** mavsum yaratiladi va siz uning kartochkasiga o'tasiz.
Birga **ball sozlamalari** ham avtomatik yaratiladi (30/70 nisbati, yozma
30 ball, og'zaki 75 ball, kechikish jarimasi 1+2). **Muddatlar esa
yaratilmaydi** — ularni o'zingiz qo'shasiz.

**Nimaga e'tibor bering:** «Is current» belgilanishi bilan 2026 mavsumi
avtomatik «joriy» bo'lmay qoladi. Bu bazada atomik ta'minlangan — bir vaqtda
faqat bitta joriy mavsum bo'la oladi.

### 1.2 Muddatlar — ikkitasini qo'lda

Mavsum kartochkasida **«Add deadline»** tugmasi. Formani ikki marta
to'ldiring — shunda uning qanday ishlashini ko'rasiz:

**Birinchi muddat:**
```
Type              Team Registration
Starts at         (bo'sh qoldiring)
Ends at           2027-03-01 18:00
Is hard deadline  ☑
Description (uz)  Jamoalarni ro'yxatdan o'tkazish muddati
Description (ru)  Срок регистрации команд
Description (en)  Team registration deadline
```

**Ikkinchi muddat:**
```
Type              Claimant Memorandum
Ends at           2027-05-10 18:00
Is hard deadline  ☑
Description (uz)  Da'vogar memorandumini topshirish muddati
Description (ru)  Срок подачи меморандума истца
Description (en)  Claimant memorandum deadline
```

**Nimaga e'tibor bering:** tavsif **uch tilda** so'raladi. Faqat o'zbekchani
to'ldirsangiz ham bo'ladi — rus va ingliz sahifalarida o'zbekcha matn
ko'rinadi. Bu butun saytdagi qoida: bo'sh til o'zbekchaga tushadi.

Muddat turi **11 xil**: jamoa ro'yxati · hakam ro'yxati · fabula · savollar ·
aniqlashtirishlar · da'vogar memorandumi · javobgar memorandumi · yozma
baholash · og'zaki raundlar · e'tirozlar · natija e'loni.

### 1.3 Qolgan 9 muddatni bir buyruq bilan

Qolganini qo'lda to'ldirish zerikarli va yangi narsa o'rgatmaydi. Serverda
shu buyruqni ishga tushiring:

```bash
cd /home/dev1/moot-platform && docker compose exec -T web python manage.py shell -c "
from django.utils import timezone
from datetime import datetime
from apps.competitions.models import Season, SeasonDeadline, DeadlineType
s = Season.objects.get(is_current=True)
tz = timezone.get_current_timezone()
plan = [
    (DeadlineType.JUDGE_REGISTRATION,     '2027-03-01', 'Hakamlarni ro\'yxatdan o\'tkazish muddati'),
    (DeadlineType.CASE_RELEASE,           '2027-03-10', 'Fabula e\'lon qilinadi'),
    (DeadlineType.CLARIFICATION_QUESTIONS,'2027-03-25', 'Aniqlashtiruvchi savollar muddati'),
    (DeadlineType.CLARIFICATIONS_RELEASE, '2027-04-05', 'Aniqlashtirishlar e\'lon qilinadi'),
    (DeadlineType.RESPONDENT_MEMORANDUM,  '2027-05-10', 'Javobgar memorandumi muddati'),
    (DeadlineType.WRITTEN_EVALUATION,     '2027-06-01', 'Yozma baholash muddati'),
    (DeadlineType.ORAL_ROUNDS,            '2027-06-20', 'Og\'zaki raundlar'),
    (DeadlineType.APPEALS,                '2027-06-25', 'E\'tirozlar muddati'),
    (DeadlineType.RESULTS_PUBLICATION,    '2027-07-01', 'Natijalar e\'lon qilinadi'),
]
for kind, day, text in plan:
    SeasonDeadline.objects.update_or_create(
        season=s, type=kind,
        defaults={'ends_at': datetime.fromisoformat(day + 'T18:00').replace(tzinfo=tz),
                  'is_hard_deadline': True, 'description_uz': text},
    )
print('muddatlar:', s.deadlines.count())
"
```

Endi `http://localhost:8350/calendar/` ni oching — muddatlaringiz ochiq
saytda ko'rinadi.

### 1.4 Sayt sozlamalari — faqat sizga ochiq

**Manzil:** `http://localhost:8350/management/settings/`

Bu yerda tashkilotchi nomi, aloqa emaili, manzil va ijtimoiy tarmoq
havolalari — uch tilda. Bittasini o'zgartiring va saqlang, keyin istalgan
sahifaning **altbilimiga** qarang: darhol yangilangan.

**Sinab ko'ring:** keyinroq administrator (`admin@moot.uz`) bilan kirib
shu manzilni oching — **403** olasiz. Bu ikki rol o'rtasidagi yagona farq.

---

## Qism 2 — Administrator: fabulani e'lon qilish

**Kim:** `admin@moot.uz` / `MootAdmin2026!`
(chiqing va boshqa hisob bilan kiring)

**Manzil:** `http://localhost:8350/management/cases/add/`

```
Title       Cloud Sovereign Ltd v. National Data Protection Authority
Version     1.0
Is final    ☐  (hozircha yo'q)
File        namuna-memorandum.pdf   (istalgan PDF bo'ladi)
```

Saqlagach ro'yxatda **«Publish»** tugmasini bosing.

**Nima bo'ladi:** fabula ochiq `http://localhost:8350/case/` sahifasida
paydo bo'ladi. E'lon qilinmaguncha u yerda ko'rinmaydi.

**Nimaga e'tibor bering:** fabulaning versiyalari bor. Keyinroq 2.0 versiyani
`Is final ☑` bilan qo'shsangiz, u 1.0 ni bekor qiladi. Haqiqiy tanlovda
fabulaga tuzatish kiritish odatiy hol.

---

## Qism 3 — Jamoa vakili: ro'yxatdan o'tishdan topshirishgacha

**Inkognito oyna oching.**

### 3.1 Akkaunt yaratish

**Manzil:** `http://localhost:8350/register/team/`

```
Email manzili      rep-a@sinov.moot.invalid
First name         Nodira
Last name          Karimova
Parol              MootTest2027!
Parolni tasdiqlang MootTest2027!
```

**Nega aynan shu domen.** Ushbu qo'llanmadagi mock manzillarning hammasi
`@sinov.moot.invalid` da tugaydi. Bu, demo ma'lumotnikidek
(`@demo.moot.invalid`), RFC 2606 bo'yicha band qilingan va hech qachon hal
bo'lmaydigan domen — haqiqiy xat bu yerga hech qachon ketmaydi. Muhimi:
u `seed_demo` (`@moot.uz`), `seed_showcase` (`@demo.moot.invalid`) va
avtomatik testlar (`@example.test`) ishlatadigan domenlarning **birortasi
bilan ham to'qnashmaydi** — shuning uchun bu hujjatdagi hisoblarni sizniki
ekanini bir qarashda tanish, va Ilova C dagi buyruq bilan boshqa hech
narsaga tegmasdan, faqat ularni o'chirish mumkin.

**Nima bo'ladi:** akkaunt yaratiladi va siz **darhol tizimga kirasiz** —
bosh sahifaga tushasiz. Fonda esa tasdiqlash havolasi bilan xat navbatga
qo'yiladi — uni keyingi qadamda ochasiz.

**Nimaga e'tibor bering:** parol kamida 10 belgi bo'lishi va email
manzilingizga o'xshamasligi kerak.

### 3.2 Email manzilni tasdiqlash

**Manzil:** `http://127.0.0.1:8025` (mailpit — dev muhitida barcha chiquvchi
xatlar shu yerda ushlanadi, tashqariga hech narsa chiqmaydi)

`rep-a@sinov.moot.invalid` ga yozilgan xatni toping va undagi tasdiqlash
havolasini bosing.

**Nima bo'ladi:** manzil **tasdiqlangan** deb belgilanadi. Buni topshirishdan
oldin qilib qo'ying — 3.7-qadamda (Topshirish) nega kerakligini ko'rasiz.

> **Nazorat qiling.** Administrator oynasida
> `http://localhost:8350/management/emails/` ni oching — shu xatning holatini
> (`queued` → `sent`) shu yerdan kuzatasiz, muvaffaqiyatsiz bo'lsa — **Retry**
> tugmasi bilan qayta navbatga qo'yasiz.

### 3.3 Kabinetga o'tish

**Manzil:** `http://localhost:8350/team/` ← **qo'lda tering**

Bu yerda «Application progress» ro'yxati bor. Hozir hammasi bo'sh.

### 3.4 Ariza

**Manzil:** `http://localhost:8350/team/apply/`

```
Name                 Oxus Advocates
Institution name     Bukhara State University
Country              Uzbekistan
City                 Bukhara
Contact email        team-a@sinov.moot.invalid
☑ I confirm that the team and its members consent to the processing…
```

**Nimaga e'tibor bering:** OTM **ro'yxatdan tanlanmaydi** — bu erkin matn
maydoni. Yozganingiz bazada bor bo'lsa, mavjudiga bog'lanadi; yo'q bo'lsa
yangisi yaratiladi. Shu sababli «bir OTMdan bitta jamoa» qoidasi nomni
normallashtirib solishtiradi.

**Rozilik belgisi majburiy** — u belgilanmasa ariza topshirilmaydi.

### 3.5 A'zolar — uchta talaba

**Manzil:** `http://localhost:8350/team/members/add/`

Uch marta to'ldiring:

```
── 1-a'zo ──
First name      Sardor
Last name       Tursunov
Middle name     Baxtiyorovich
Birth date      2004-03-12
Email manzili   member-a1@sinov.moot.invalid
Study level     Bachelor
Course          3
Student document   (istalgan PDF — ixtiyoriy)

── 2-a'zo ──
First name      Malika
Last name       Yo'ldosheva
Middle name     Anvarovna
Birth date      2003-11-05
Email manzili   member-a2@sinov.moot.invalid
Study level     Bachelor
Course          4

── 3-a'zo ──
First name      Jasur
Last name       Ochilov
Middle name     Ravshanovich
Birth date      2002-07-22
Email manzili   member-a3@sinov.moot.invalid
Study level     Master
Course          1
```

**Nimaga e'tibor bering:** har talabaning **email manzili** so'raladi va u
**majburiy** (talabaning login identifikatori emas, shunchaki aloqa uchun ham
emas) — **«bir talaba bir mavsumda faqat bitta jamoada»** qoidasi (FR-TEAM-005)
aynan shu manzil bo'yicha tekshiriladi.

**Sinab ko'ring:** to'rtinchi a'zoni `member-a1@sinov.moot.invalid` manzili
bilan qo'shing va arizani topshirmoqchi bo'ling — *«Duplicate member email
addresses inside the team»* xatosi chiqadi. Keyin uni o'chirib tashlang.

### 3.6 Murabbiy

**Manzil:** `http://localhost:8350/team/coach/`

```
First name      Dilshod
Last name       Rahimov
Position        Yuridik fakultet dotsenti
Institution     Bukhara State University
Email manzili   coach-a@sinov.moot.invalid
```

Jamoada **ko'pi bilan bitta** murabbiy bo'ladi — bu bazada qat'iy. (Murabbiy
manzili ixtiyoriy — bo'sh qoldirsangiz ham bo'ladi.)

### 3.7 Topshirish

`http://localhost:8350/team/` ga qayting va **«Submit application»** bosing.

**Nima bo'ladi:** holat `draft` → `submitted`. Endi ariza tahrirlanmaydi.

**Agar 3.2-qadamni o'tkazib yuborgan bo'lsangiz:** tugma xato beradi —
*«Confirm your email address before submitting the application»*. Bu tekshiruv
brauzerda emas, serverda (FR-AUTH-002): tasdiqlanmagan manzil bilan ariza
topshirib bo'lmaydi. Mailpit'ga qaytib havolani bosing, keyin qayta urining.

**Nimaga e'tibor bering — bu muhim:** dashboarddagi ro'yxat 5 ta band
ko'rsatadi, lekin server ulardan faqat to'rttasini tekshiradi:

| Ro'yxatda | Haqiqatan majburiymi |
|---|---|
| Jamoa ma'lumoti to'ldirilgan | ✅ ha |
| A'zolar 2–4 ta | ✅ ha |
| Murabbiy qo'shilgan | ❌ **yo'q** |
| A'zolar hujjati yuklangan | ❌ **yo'q** |
| Ariza topshirilgan | ✅ natija |

Ya'ni murabbiysiz va hujjatsiz ham topshirsa bo'ladi. Ro'yxat maslahat,
qoida emas.

---

## Qism 4 — Administrator: jamoani tasdiqlash

**Oddiy oynaga qayting**, administrator sifatida.

**Manzil:** `http://localhost:8350/management/teams/`

«Oxus Advocates» ni oching. Ketma-ket:

1. **«Start review»** → holat `under_review`
2. **«Approve»** → holat `approved`

**Nima bo'ladi:** tasdiqlangan zahoti jamoaga **anonim shifr** beriladi —
`IDL-2027-XNNNN` ko'rinishida (masalan `IDL-2027-K4821`). **Bu shifrni
yozib qo'ying** — memorandum fayl nomida u kerak bo'ladi.

**Nimaga e'tibor bering:** shifr tasodifiy generator bilan beriladi va
ochiq saytda hech qayerda chiqmaydi. Butun anonimlik shu bitta qatorga
tayanadi.

**Sinab ko'ring:** `Needs correction` tugmasi ham bor — u arizani sabab
bilan jamoaga qaytaradi va jamoa uni yana tahrirlay oladi.

---

## Qism 5 — Hakam: anketa to'ldirish

**Boshqa brauzer oching** (Safari yoki Firefox).

### 5.1 Akkaunt

**Manzil:** `http://localhost:8350/register/judge/`

```
Email manzili      judge-1@sinov.moot.invalid
First name         Bahodir
Last name          Ismoilov
Parol              MootTest2027!
Parolni tasdiqlang MootTest2027!
```

### 5.2 Email manzilni tasdiqlash

**Manzil:** `http://127.0.0.1:8025` (mailpit)

`judge-1@sinov.moot.invalid` ga yozilgan xatni toping va tasdiqlash
havolasini bosing — 5.7-qadamda (Topshirish) bu shart bo'ladi. Xohlasangiz
administrator oynasida `http://localhost:8350/management/emails/` dan
yuborilganini tekshiring (3.2-qadamga qarang).

### 5.3 Profil

**Manzil:** `http://localhost:8350/judge/profile/`

```
Organization           Toshkent davlat yuridik universiteti
Position               Axborot huquqi kafedrasi dotsenti
Country                Uzbekistan
Years of experience    11
Biography              Raqamli huquq va shaxsiy ma'lumotlar himoyasi
                       bo'yicha mutaxassis. 2015-yildan beri xalqaro
                       sud-musobaqalarida hakam.
Languages              Uzbek, Russian, English
```

**Nimaga e'tibor bering:** bu yerda email maydoni **yo'q** — u akkauntga
tegishli va profil formasida takrorlanmaydi. Yon tomonda faqat ko'rsatiladi.

### 5.4 Ekspertiza

**Manzil:** `http://localhost:8350/judge/expertise/`

Ikki marta qo'shing:

```
Area   Digital / IT Law          Note   Ma'lumotlar himoyasi, bulut xizmatlari
Area   Data Protection & Privacy Note   GDPR va milliy qonunchilik
```

Ettita soha bor: Digital / IT Law · International Law · Arbitration ·
Data Protection & Privacy · Intellectual Property · Commercial Law · Other.
Bir sohani ikki marta qo'shib bo'lmaydi.

### 5.5 Hujjat — **yagona majburiy qadam**

**Manzil:** `http://localhost:8350/judge/documents/`

```
Type   CV / Resume
Fayl          namuna-cv.pdf
```

**Nimaga e'tibor bering:** dashboardda 4 bandli ro'yxat turadi, lekin
arizani topshirish uchun server **faqat shuni** talab qiladi — kamida bitta
hujjat. Profilsiz va ekspertizasiz ham topshirsa bo'ladi.

### 5.6 Bandlik

**Manzil:** `http://localhost:8350/judge/availability/`

```
Start at    2027-06-15 09:00
End at      2027-06-20 18:00
Available   ☑
Note        Og'zaki raundlar haftasi
```

Bu bo'lim **istalgan vaqtda** tahrirlanadi — ariza tasdiqlangandan keyin
ham. Qolgan bo'limlar esa topshirilgach qulflanadi.

### 5.7 Manfaatlar to'qnashuvi

**Manzil:** `http://localhost:8350/judge/conflicts/`

```
Declaration type   Specific Institution
Team               (bo'sh qoldiring)
Institution        Samarkand State University
Has conflict       ☑
Details            Ushbu universitetda dars beraman.
```

Saqlagach ro'yxatda **«Confirm»** bosing.

**Nimaga e'tibor bering:** «Team» ro'yxatida jamoalar **faqat shifr bilan**
chiqadi — nom yo'q. Hakam konflikt e'lon qilayotganda ham jamoani nomidan
tanimaydi. OTM nomi esa ochiq — u maxfiy emas.

**Diqqat — nega o'z OTMingiz emas:** deklaratsiya haqiqatda ishlaydi.
Bu yerda «Bukhara State University» ni tanlasangiz, Bahodir Oxus Advocates
memorandumini ham, uning og'zaki raundini ham olmaydi. Sizda esa jami
3 hakam, bitta raundga esa aynan 3 tasi kerak — 10.3 qadam
`Only 2 eligible judges found, 3 required` xatosi bilan to'xtaydi. Shuning
uchun 2027 mavsumida jamoasi bo'lmagan OTM tanlanadi.

### 5.8 Topshirish

`http://localhost:8350/judge/` → **«Submit application»**

**Agar 5.2-qadamni o'tkazib yuborgan bo'lsangiz:** tugma xato beradi — email
manzil tasdiqlanmaguncha ariza topshirilmaydi (FR-AUTH-002), xuddi 3.7-qadamdagi
jamoa arizasi kabi.

### 5.9 Qolgan ikki hakamni bir buyruq bilan

Og'zaki raund uchun **toq sonli** hakam kerak (standart 3 ta), yozma
baholashda esa har memorandumga 2 hakam biriktiriladi. Qolgan ikkitasini
qo'lda to'ldirish yangi narsa ko'rsatmaydi — serverda:

```bash
cd /home/dev1/moot-platform && docker compose exec -T web python manage.py shell -c "
from django.utils import timezone
from apps.accounts.models import User, Roles
from apps.judges.models import JudgeProfile, JudgeExpertise, JudgeDocument, ExpertiseArea, JudgeStatus
from apps.judges.services import submit_application
from django.core.files.base import ContentFile
spec = [
    ('judge-2@sinov.moot.invalid', 'Kamola',  'Rasulova', 'Xalqaro huquq markazi', 'Uzbekistan',  8, ExpertiseArea.INTERNATIONAL_LAW),
    ('judge-3@sinov.moot.invalid', 'Rustam',  'Aliyev',   'Toshkent arbitraj markazi', 'Uzbekistan', 14, ExpertiseArea.ARBITRATION),
]
pdf = open('docs/namunalar/namuna-memorandum.pdf','rb').read()
for email, first, last, org, country, years, area in spec:
    # email_verified_at bu yerda darhol o'rnatiladi: submit_application()
    # require_verified_email() ni chaqiradi (FR-AUTH-002), aks holda pastdagi
    # submit_application() chaqiruvi xato beradi.
    u, _ = User.objects.get_or_create(email=email, defaults={'role': Roles.JUDGE, 'first_name': first, 'last_name': last, 'email_verified_at': timezone.now()})
    u.set_password('MootTest2027!'); u.role = Roles.JUDGE; u.email_verified_at = timezone.now(); u.save()
    p, _ = JudgeProfile.objects.get_or_create(user=u)
    p.organization, p.country, p.years_of_experience = org, country, years
    p.status = JudgeStatus.DRAFT; p.save()
    JudgeExpertise.objects.get_or_create(judge=p, area=area)
    if not p.documents.exists():
        d = JudgeDocument(judge=p, document_type='cv')
        d.file.save(f'{last.lower()}-cv.pdf', ContentFile(pdf), save=True)
    if p.status == JudgeStatus.DRAFT:
        submit_application(p, actor=u)
    print(email, p.status)
"
```

Buyruq ikkisining arizasini **topshirilgan** holatiga ham o'tkazadi —
6-qismda ularni tasdiqlaysiz.

**Diqqat:** administrator hakamni qoralamadan to'g'ridan-to'g'ri tasdiqlay
**olmaydi**. Yo'l qat'iy: `qoralama → topshirilgan → ko'rib chiqilmoqda →
tasdiqlangan`. Hakam o'zi topshirmasa administrator
`draft → approved is not allowed` xatosini oladi.

---

## Qism 6 — Administrator: hakamlarni tasdiqlash

**Manzil:** `http://localhost:8350/management/judges/`

Har bir hakam uchun: **«Start review»** → **«Approve»**.

Keyin hakam kartochkasida **«Workload»** bo'limi — bir hakamga nechta yozma
ish va nechta og'zaki raund berilishi mumkinligi. Standart 4/4, o'zgartirib
ko'ring.

**Manzil:** `http://localhost:8350/management/judges/conflicts/`

Bu yerda barcha hakamlarning konflikt deklaratsiyalari bir joyda ko'rinadi.
Bahodir Ismoilovning «Samarkand State University» konflikti shu yerda
turibdi — biriktirish algoritmi uni hisobga oladi.

---

## Qism 7 — Jamoa: savol va memorandum

**Inkognito oynaga qayting** (jamoa vakili).

### 7.1 Aniqlashtiruvchi savol

**Manzil:** `http://localhost:8350/team/questions/`

```
Fabulaning 14-bandida "muhim infratuzilma operatori" atamasi ishlatilgan.
Ushbu atama Nizomning 3-moddasidagi ta'rif bilan bir xilmi, yoki fabula
maqsadida kengroq talqin qilinadimi? Aniqlashtirishingizni so'raymiz.
```

**Nimaga e'tibor bering:** savol yuborish uchun jamoa **tasdiqlangan**
bo'lishi va savol muddati o'tmagan bo'lishi kerak.

### 7.2 Memorandum yuklash

Avval fayllarni to'g'ri nomlang. Jamoangizning shifri `IDL-2027-XNNNN`
(4-qismda yozib olgansiz). iMac terminalida:

```bash
cd ~/Downloads
CODE=IDL-2027-XNNNN      # ← o'z shifringizni yozing
cp namuna-memorandum.pdf  "$CODE-claimant.pdf"
cp namuna-memorandum.docx "$CODE-claimant.docx"
cp namuna-memorandum.pdf  "$CODE-respondent.pdf"
cp namuna-memorandum.docx "$CODE-respondent.docx"
```

**Manzil:** `http://localhost:8350/team/memorandums/claimant/upload/`

```
Memorandum (PDF)               IDL-2027-XNNNN-claimant.pdf
Editable file (DOC/DOCX)       IDL-2027-XNNNN-claimant.docx
```

Keyin xuddi shunday `respondent` tomoni uchun:
`http://localhost:8350/team/memorandums/respondent/upload/`

**Fayl nomiga ikkita qoida bor:**

1. Nomda **shifr bo'lishi shart** — bo'lmasa yuklanmaydi
2. Nomda **jamoa yoki OTM nomidan 3 belgidan uzun birorta so'z bo'lmasligi
   kerak** — ya'ni `oxus`, `advocates`, `bukhara`, `state`, `university`
   taqiqlangan

**Sinab ko'ring — ikkala qoidani alohida:**

```
memo.pdf                        →  «Fayl nomida shifringiz IDL-2027-XNNNN
                                    bo'lishi shart»
IDL-2027-XNNNN-oxus.pdf         →  «...jamoangiz yoki OTM nomini oshkor
                                    qilmasligi kerak ("oxus")»
```

Shifr tekshiruvi birinchi ishlaydi — shuning uchun `oxus-memo.pdf` da
jamoa nomi haqidagi xato emas, shifr haqidagi xato chiqadi.

**Nimaga e'tibor bering:** yuklangandan keyin fayl fon rejimida tekshiriladi —
antivirus va **metadata anonimligi**. Agar hujjat xossalarida jamoa nomi
yoki a'zo ismi bo'lsa, memorandum «tekshiruvda» holatiga o'tadi va hakamga
biriktirilmaydi. Namuna fayllarning metadatasi ataylab bo'sh.

`http://localhost:8350/team/memorandums/claimant/versions/` — versiyalar
tarixi. Har yuklash yangi versiya yaratadi, eskisi o'chmaydi.

---

## Qism 8 — Administrator: savollar, aniqlashtirishlar, biriktirish

### 8.1 Savolga qaror

**Manzil:** `http://localhost:8350/management/cases/questions/`
**Menyudan:** «Tanlov» → «Savollar»

Savol holati zanjir bo'yicha yuradi — **to'g'ridan-to'g'ri qabul qilib
bo'lmaydi** (`QUESTION_TRANSITIONS`, `apps/cases/services.py`):

```
Topshirilgan → Ko'rib chiqilmoqda → Qabul qilingan
                                 └→ Rad etilgan
```

Jamoa savoli qatorining «Holatni yangilash» ustunida ikki marta ish qilinadi:

1. **«Ko'rib chiqilmoqda»** → **«Qo'llash»**
2. **«Qabul qilingan»** → izoh yozing → **«Qo'llash»**

Tanlov ro'yxatida faqat shu holatdan o'tish mumkin bo'lgan variantlar turadi;
yakuniy holatda (rad etilgan / kiritilgan) forma umuman chiqmaydi.

### 8.2 Aniqlashtirish to'plami

**Manzil:** `http://localhost:8350/management/cases/batches/`
**Menyudan:** «Tanlov» → «Izohlar»

**«Yangi to'plam»** tugmasini bosing:

```
Mavsum      International Digital Law Moot 2027   ← ALMASHTIRISH SHART
Sarlavha    1-aniqlashtirishlar to'plami
Fayl        (bo'sh qoldiring)
```

«Mavsum» bo'sh («---------») kelib turadi — 2027 ni qo'lda tanlamasangiz
forma o'tmaydi. **«Yaratish»**.

To'plam sahifasi ochiladi. **«Izoh qo'shish»** bo'limini to'ldiring:

```
Qabul qilingan savolga bog'lash    IDL-2027-… — Fabulaning 14-bandida…
Savolning ommaviy matni            Fabulaning 14-bandidagi "muhim
                                   infratuzilma operatori" atamasi
Javob                              Ushbu atama fabula maqsadida Nizomning
                                   3-moddasidagi ta'rif bilan bir xil ma'noda
                                   ishlatiladi. Kengroq talqin ko'zda tutilmagan.
Ko'rsatish tartibi                 1
```

Bog'lash ro'yxatida **faqat shu mavsumning «Qabul qilingan» savollari**
chiqadi — 8.1 bajarilmagan bo'lsa ro'yxat bo'sh bo'ladi.

Keyin o'ng ustundagi **«To'plamni e'lon qilish»**.

**Nimaga e'tibor bering:** e'lon qilishdan oldin tasdiq so'raladi va u
**barcha tasdiqlangan jamoalarga bir vaqtda** bildirishnoma yuboradi.
Buni bekor qilib bo'lmaydi — shuning uchun ikki marta so'raydi.

Natijani ochiq saytda ko'ring: `http://localhost:8350/clarifications/`

### 8.3 Hakamlarni biriktirish

**Manzil:** `http://localhost:8350/management/written-evaluations/`

Sahifa tepasidagi **«Assign judges»** tugmasini bosing. (Bu tugma, alohida
sahifa emas — manzilini terib ochib bo'lmaydi.)

**Nima bo'ladi:** har memorandumga **2 hakam** avtomatik biriktiriladi.
Algoritm konfliktlarni va yuklama limitini hisobga oladi. Bahodir Ismoilov
«Samarkand State University» bilan konflikt e'lon qilgan, o'sha OTMdan 2027
mavsumda jamoa yo'q — shuning uchun u chetlatilmaydi va sizning
memorandumingizni olishi mumkin.

Chetlashni o'z ko'zingiz bilan ko'rmoqchi bo'lsangiz: Bahodirga
«Bukhara State University» konfliktini ham qo'shib, biriktirishni qayta
ishga tushiring — u ro'yxatdan chiqib ketadi. Lekin keyin o'sha
deklaratsiyani o'chirib tashlang, aks holda og'zaki raundga hakam
yetmaydi (10.3).

**Manzil:** `http://localhost:8350/management/written-evaluations/`
— biriktirmalar ro'yxati.

---

## Qism 9 — Hakam: yozma baholash

**Hakam brauzeriga qayting.**

**Manzil:** `http://localhost:8350/judge/assignments/` ← **qo'lda tering**
(dashboardda bu sahifaga havola yo'q)

Biriktirmani oching. Yuqorida **jamoa shifri** turadi — nom yo'q.
**«Download memorandum»** bilan PDF'ni oching: fayl `IDL-2027-XNNNN-claimant-v1.pdf`
nomi bilan tushadi, jamoa qanday nomlagan bo'lsa ham.

Ballarni qo'ying:

```
Legal analysis / 10     8.5
Facts / 5               4
Sources / 3             2.5
Structure / 5           4
Formatting / 7          6
Comments                Huquqiy tahlil kuchli, manbalar yetarli.
                        Rasmiylashtirishda kichik kamchiliklar bor.
☐ The document reveals the team's identity
```

Avval **«Save draft»** bosing — sahifa saqlanadi, lekin baho hali
topshirilmagan. Keyin **«Submit final evaluation»**.

**Nimaga e'tibor bering:** topshirilgach baho **qulflanadi** — hakam uni
o'zgartira olmaydi. Faqat administrator sabab ko'rsatib qayta ocha oladi
(`/management/written-evaluations/`).

Ballar 0.5 qadam bilan qo'yiladi. Jami 30 ball.

---

## Qism 10 — Administrator: og'zaki raundlar

Og'zaki raund **ikki jamoani** juftlaydi. Sizda hozir bitta jamoa bor —
ikkinchisini yarating:

```bash
cd /home/dev1/moot-platform && docker compose exec -T web python manage.py shell -c "
from apps.accounts.models import User, Roles
from apps.competitions.models import Season
from apps.institutions.models import Institution
from apps.teams.models import Team, TeamMember, TeamStatus
from apps.teams.services import approve_team
s = Season.objects.get(slug='idlm-2027')
u, _ = User.objects.get_or_create(email='rep-b@sinov.moot.invalid', defaults={'role': Roles.TEAM, 'first_name': 'Zulfiya', 'last_name': 'Seytnazarova'})
u.set_password('MootTest2027!'); u.role = Roles.TEAM; u.save()
# country/city Team da emas, Institution da saqlanadi
inst = Institution.get_or_create_by_name('Karakalpak State University', country='Uzbekistan', city='Nukus')
t, _ = Team.objects.get_or_create(season=s, representative_user=u, defaults={'name': 'Amudarya Jurists', 'institution': inst, 'contact_email': 'team-b@sinov.moot.invalid', 'consent_confirmed': True})
for first, last, email in [('Aziz','Qalandarov','member-b1@sinov.moot.invalid'), ('Gulnora','Bekmurodova','member-b2@sinov.moot.invalid')]:
    TeamMember.objects.get_or_create(team=t, email=email, defaults={'first_name': first, 'last_name': last, 'study_level': 'bachelor'})
if t.status != TeamStatus.APPROVED:
    t.status = TeamStatus.UNDER_REVIEW; t.save()
    approve_team(t, actor=User.objects.filter(role=Roles.ADMIN).first())
t.refresh_from_db(); print(t.name, t.status, t.anonymous_code)
"
```

### 10.1 Zal

**Manzil:** `http://localhost:8350/management/rounds/venues/add/`

```
Name        Katta sud zali
Room        3-qavat, 305-xona
Type        Offline
```

### 10.2 Bosqich

**Manzil:** `http://localhost:8350/management/rounds/`

Sahifadagi **«Add stage»** formasini to'ldiring:

```
Name       Chorak final
Order      1
Type       Qualifying
```

Bu manzilni to'g'ridan-to'g'ri terib bo'lmaydi — bosqich qo'shish
sahifa emas, shu sahifadagi forma.

Bosqich kartochkasida **«Generate pairings (random)»** — juftliklar
avtomatik tuziladi.

### 10.3 Raund

**Manzil:** `http://localhost:8350/management/rounds/rounds/`

Yaratilgan raundni oching va ketma-ket:

1. **«Schedule»** — vaqt va zal: `2027-06-16 10:00`, «Katta sud zali»
2. **«Assign judges»** — uchala hakamni belgilang (**toq son bo'lishi shart**)
3. **«Create timers»** — 4 ta segment yaratiladi
4. **«Issue operator link»** — havola chiqadi

**⚠️ Havolani darhol nusxalang.** U faqat bir marta ko'rsatiladi va 8 soat
amal qiladi. Bazada faqat uning kriptografik izi saqlanadi.

---

## Qism 11 — Taymer operatori

**Yangi inkognito oyna oching** va nusxalangan havolani joylashtiring.

Ekranda:
- sayt menyusi **yo'q** — faqat taymer
- yuqorida ikki jamoa **shifr bilan**
- 4 ta segment: da'vogar asosiy (15 daq) · da'vogar javobi (3 daq) ·
  javobgar asosiy (15 daq) · javobgar yakuniy javobi (3 daq)

**Sinab ko'ring:**
1. Birinchi segmentda **Start** bosing
2. 10 soniya kuting
3. **Pause**
4. Sahifani **F5** bilan yangilang
5. **Resume**

Vaqt **to'g'ri joyidan** davom etadi. Sabab: hisob brauzerda emas, serverda
yuritiladi. Zaldagi noutbuk o'chib qolsa ham raund vaqti yo'qolmaydi.

**Yana sinab ko'ring:** havoladagi tokenning bir nechta belgisini
o'zgartirib oching — **403**, «Bu taymer havolasi yaroqsiz yoki muddati
o'tgan».

---

## Qism 12 — Hakam: og'zaki baholash

**Hakam brauzeri.**

**Manzil:** `http://localhost:8350/judge/rounds/` ← **qo'lda tering**

Raundni oching, jamoalardan birini baholang:

```
Legal knowledge & depth of argumentation / 15   12
Answers to questions / 15                       11.5
Advocacy skill & time management / 15           13
Rebuttal / 15                                   11
Courtroom etiquette / 15                        14
Comments   Kuchli chiqish, savollarga ishonchli javob berdi.

── Notiq ballari ──
Sardor Tursunov     Score 42.5   ☑ Best-speaker eligible
Malika Yo'ldosheva  Score 39     ☑ Best-speaker eligible
Jasur Ochilov       (bo'sh qoldiring — chiqmagan)
```

**Nimaga e'tibor bering:** bu yerda **notiqlarning haqiqiy ismlari**
ko'rinadi. Bu anonimlik buzilishi emas — og'zaki bosqichda hakam notiqni
jonli ko'rib turadi, va eng yaxshi notiq mukofoti ismga beriladi. Jamoa
nomi esa bu yerda ham yo'q.

**Diqqat:** og'zaki baholashda **«Save draft» yo'q**. Bir marta
topshirilgach qulflanadi va uni **hech kim**, hatto administrator ham
qayta ocha olmaydi.

Ikkinchi jamoani ham baholang, keyin qolgan ikki hakam bilan ham xuddi
shunday qiling (uchala hakam ham baholashi kerak).

Baholash tugagach administrator raundni **«Finalize»** qiladi.

---

## Qism 13 — Jamoa: e'tiroz

**Jamoa oynasi.**

**Manzil:** `http://localhost:8350/team/appeals/new/`

```
Description        Chorak final raundida javobgar tomonga ajratilgan vaqt
                   belgilangan reglamentdan oshib ketdi. Taymer yozuvida
                   bu ko'rinadi deb hisoblaymiz.
Requested action   Raund yozuvini qayta ko'rib chiqishni so'raymiz.
Related round      Chorak final — Round 1
Evidence files     (ixtiyoriy)
```

**Nimaga e'tibor bering:** forma ustidagi ogohlantirishni o'qing —
**hakamning huquqiy pozitsiyasiga yoki bahosiga e'tiroz qabul qilinmaydi.**
Faqat protsessual buzilish. Bu qoida shu yerda ochiq yozilgan.

---

## Qism 14 — Administrator: e'tiroz, natija, sertifikat

### 14.1 E'tirozga qaror

**Manzil:** `http://localhost:8350/management/appeals/`

E'tirozni oching, holatini o'zgartiring (`Under review` → `Rejected` yoki
`Satisfied`), sabab yozing. **«Add penalty»** bilan jamoaga jarima ham
qo'sha olasiz — u yakuniy balldan ayriladi.

### 14.2 Natijalarni hisoblash

**Manzil:** `http://localhost:8350/management/results/`

**«Calculate»** bosing.

**Nima bo'ladi:** har jamoa uchun hisoblanadi:

```
yozma foizi   = (ikki memorandum o'rtachasi / 30) × 100
og'zaki foizi = (raundlar o'rtachasi / 75) × 100
yakuniy       = yozma% × 0.30 + og'zaki% × 0.70 − jarimalar
```

Jadvalda har bir ustun ko'rinadi — raqam qayerdan chiqqani yashirin emas.

**«Advance»** bilan natijani `Published` holatiga o'tkazing.

### 14.3 Mukofotlar

**Manzil:** `http://localhost:8350/management/results/`

Shu sahifadagi **«Add award»** formasini to'ldiring:

```
Title (uz)        Eng yaxshi notiq
Title (ru)        Лучший оратор
Title (en)        Best Speaker
Description (uz)  Og'zaki bosqichda eng yuqori individual ball
```

### 14.4 Sertifikatlar

**Manzil:** `http://localhost:8350/management/certificates/`

**«Bulk generate»** — barcha ishtirokchilarga PDF sertifikat yaratiladi.

Bittasining seriya raqamini nusxalang (`IDL-2027-C00001` ko'rinishida) va
ochiq sahifada tekshiring:

**Manzil:** `http://localhost:8350/certificates/verify/`

**Sinab ko'ring:** `SOXTA123` yozib ham urinib ko'ring — «topilmadi».

**Nimaga e'tibor bering:** sertifikat faylini **seriya raqami bilan yuklab
bo'lmaydi** — faqat QR kodidagi 32 belgili tekshirish kodi bilan. Ya'ni
raqamlarni ketma-ket sinab, birovning sertifikatini yuklab olib bo'lmaydi.

---

## Qism 15 — Mehmon: endi ochiq sayt nima ko'rsatadi

**Chiqing yoki inkognito oyna oching.**

| Manzil | Nima ko'rasiz |
|---|---|
| `/` | 2027 mavsumi, muddatlar, yangiliklar |
| `/calendar/` | 1.2-bo'limda qo'ygan muddatlaringiz |
| `/case/` | E'lon qilgan fabulangiz |
| `/clarifications/` | E'lon qilgan aniqlashtirishlaringiz |
| `/results/` | Hisoblagan reytingingiz |
| `/certificates/verify/` | Sertifikat tekshiruvi |

Til almashtirgichdan **RU** va **EN** ni bosing — muddat tavsiflari,
yangiliklar, FAQ hammasi tarjima bo'ladi. Tarjimasi yo'q joylar o'zbekchada
qoladi.

**Nimaga e'tibor bering:** `/results/` da jamoa **nomlari** ko'rinadi, lekin
`IDL-2027-` shifrlari **yo'q**. Shifr faqat baholash jarayoni uchun —
u tugagach kerak emas.

---

## Ilova A — mock ma'lumot katalogi

### Mavsum
```
Name       International Digital Law Moot 2027
Year       2027
Slug       idlm-2027
Status     Registration Open
Starts     2027-01-15 09:00        Ends   2027-12-20 18:00
Is current ☑
```

### Hisoblar

Barcha mock manzillar `@sinov.moot.invalid` da — nega aynan shu domen: 3.1
qadamiga qarang. Bu, demo va test domenlaridan mustaqil bo'lgani uchun,
Ilova C dagi tozalash buyrug'ini aniq va xavfsiz qiladi.

| Rol | Email | Parol |
|---|---|---|
| Superadministrator | `superadmin@moot.uz` | `MootAdmin2026!` |
| Administrator | `admin@moot.uz` | `MootAdmin2026!` |
| Jamoa A vakili — Nodira Karimova | `rep-a@sinov.moot.invalid` | `MootTest2027!` |
| Jamoa B vakili — Zulfiya Seytnazarova | `rep-b@sinov.moot.invalid` | `MootTest2027!` |
| Hakam 1 — Bahodir Ismoilov | `judge-1@sinov.moot.invalid` | `MootTest2027!` |
| Hakam 2 — Kamola Rasulova | `judge-2@sinov.moot.invalid` | `MootTest2027!` |
| Hakam 3 — Rustam Aliyev | `judge-3@sinov.moot.invalid` | `MootTest2027!` |

### Jamoa A — Oxus Advocates
```
Institution   Bukhara State University
Country       Uzbekistan          City   Bukhara
Team email    team-a@sinov.moot.invalid

A'zolar:
  Sardor  Tursunov    Baxtiyorovich  2004-03-12  member-a1@sinov.moot.invalid  Bachelor  3
  Malika  Yo'ldosheva Anvarovna      2003-11-05  member-a2@sinov.moot.invalid  Bachelor  4
  Jasur   Ochilov     Ravshanovich   2002-07-22  member-a3@sinov.moot.invalid  Master    1

Murabbiy:
  Dilshod Rahimov · Yuridik fakultet dotsenti · coach-a@sinov.moot.invalid
```

### Jamoa B — Amudarya Jurists
```
Institution   Karakalpak State University
Country       Uzbekistan          City   Nukus
Team email    team-b@sinov.moot.invalid

A'zolar:
  Aziz    Qalandarov    member-b1@sinov.moot.invalid  Bachelor  4
  Gulnora Bekmurodova   member-b2@sinov.moot.invalid  Bachelor  3

Murabbiy:
  Otabek Nurmatov · Kafedra mudiri · coach-b@sinov.moot.invalid
```

### Hakamlar
```
Bahodir Ismoilov · TDYU · Axborot huquqi dotsenti · Uzbekistan · 11 yil
   Ekspertiza: Digital / IT Law, Data Protection & Privacy
   Konflikt:   Samarkand State University (bor)

Kamola Rasulova · Xalqaro huquq markazi · Maslahatchi · Uzbekistan · 8 yil
   Ekspertiza: International Law

Rustam Aliyev · Toshkent arbitraj markazi · Arbitr · Uzbekistan · 14 yil
   Ekspertiza: Arbitration
```

### Zal va bosqich
```
Zal        Katta sud zali · 3-qavat, 305-xona · Offline
Bosqich    Chorak final · tartib 1 · Qualifying
Raund      2027-06-16 10:00 · Katta sud zali · 3 hakam
```

---

## Ilova B — tuzoqlar

Bular ekranda bir narsa deydi, serverda boshqacha ishlaydi. Hammasi koddan
tekshirilgan:

| Ekranda | Haqiqatda |
|---|---|
| Jamoa dashboardi 5 bandli ro'yxat ko'rsatadi | Server faqat 4 tasini tekshiradi — **murabbiy va talaba hujjati majburiy emas** |
| Hakam dashboardi 4 band ko'rsatadi | Server faqat **bittasini** tekshiradi — kamida bitta hujjat |
| Kirgach kabinetga tushaman | Bosh sahifaga tushasiz — `/team/` va `/judge/` ni qo'lda terasiz |
| Hakam kabinetida ish sahifalari bor | `/judge/assignments/` va `/judge/rounds/` ga **havola yo'q** |
| Fayl tanlashda `.pdf, .doc, .docx` yozilgan | Server `.jpg`, `.jpeg`, `.png` ni ham qabul qiladi |
| Og'zaki bahoni qayta ochsa bo'ladi | Yozma uchun mumkin, **og'zaki uchun yo'q** |
| Ro'yxat muddati o'tsa yopiladi | Yopilmaydi — faqat ogohlantiruvchi yozuv chiqadi |
| Sun'iy intellekt deklaratsiyasi majburiy | Talab qilinmaydi |
| Manfaatlar to'qnashuvi deklaratsiyasi majburiy | Talab qilinmaydi — arizani deklaratsiyasiz ham topshirasiz |
| 3 hakam bor, raundga 3 kerak — yetadi | Bittasi konflikt e'lon qilsa yetmaydi: `Only 2 eligible judges found, 3 required` |

---

## Ilova C — qayta boshlash va eski holatga qaytish

### Faqat 2026 demo mavsumini qaytarish

Sinov mavsumingiz qoladi, lekin ochiq sayt yana tugagan demo mavsumini
ko'rsatadi:

```bash
cd /home/dev1/moot-platform && docker compose exec -T web python manage.py shell -c "
from apps.competitions.models import Season
s = Season.objects.get(slug='idlm-2026'); s.is_current = True; s.save()
print('joriy mavsum:', Season.objects.get(is_current=True).name)
"
```

### Hammasini noldan boshlash

Baza butunlay tozalanadi va demo ma'lumot qaytadan yaratiladi. Sizning
2027 mavsumingiz ham, mock hisoblaringiz ham **o'chadi**:

```bash
cd /home/dev1/moot-platform
docker compose down
docker volume rm moot-platform_pgdata
docker compose up -d db redis mailpit web worker beat tailwind
sleep 10
docker compose exec -T web python manage.py migrate
docker compose exec -T web python manage.py seed_demo --admin-email 'admin@moot.uz' --admin-password 'MootAdmin2026!'
docker compose exec -T web python manage.py seed_showcase --reset
```

### Faqat sinov ma'lumotini o'chirish

2026 demo mavsumiga tegmasdan, faqat siz yaratganini olib tashlaydi:

```bash
cd /home/dev1/moot-platform && docker compose exec -T web python manage.py shell -c "
from apps.accounts.models import User
from apps.competitions.models import Season
User.objects.filter(email__endswith='@sinov.moot.invalid').delete()
Season.objects.filter(slug='idlm-2027').delete()
s = Season.objects.get(slug='idlm-2026'); s.is_current = True; s.save()
print('tozalandi, joriy mavsum:', s.name)
"
```

---

## Keyingi o'qish

| Savol | Fayl |
|---|---|
| Platforma nima va nima uchun | `docs/tanishuv.md` |
| Barcha formulalar, ishlangan misollar bilan | `docs/business-formulas.md` |
| Qaysi manzil qaysi rolga ochiq | `docs/url-map.md` |
| Administrator mavsum davomida nima qiladi | `docs/admin-guide.md` |
| Autentifikatsiya va pochta bo'yicha TZ dan chetlashishlar | `docs/tz-chetlashish.md` |
