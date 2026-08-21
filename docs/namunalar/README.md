# Namuna fayllar

Platformani sinab ko'rish uchun yuklanadigan fayllar. Ular
[`docs/rollar-boyicha-sinov.md`](../rollar-boyicha-sinov.md) da ishlatiladi.

| Fayl | Kim yuklaydi | Qayerga |
|---|---|---|
| `namuna-fabula.pdf` | administrator | Tanlov → Fabula |
| `namuna-cv.pdf` | hakam | kabinetdagi **Hujjatlar** bo'limi |
| `namuna-memorandum.pdf` | jamoa | kabinetdagi `pdf_file` maydoni |
| `namuna-memorandum.docx` | jamoa | kabinetdagi `editable_file` maydoni |

Fabula bitta va hamma jamoaga umumiy — uni tashkilotchi e'lon qiladi.
Memorandum esa har jamoada ikkitadan (da'vogar va javobgar tomoni uchun) va
uni jamoaning o'zi yuklaydi. Ikkalasini aralashtirib yubormaslik uchun
fayllar alohida nomlangan.

## Nega alohida fayl kerak

Memorandum yuklangach fon rejimida ikki tekshiruvdan o'tadi: antivirus va
**metadata anonimligi**. Ikkinchisi hujjatning ichki xossalarini
(PDF `/Author`, `/Title`, `/Creator`, `/Producer`, `/Subject`; DOCX
`author`, `last_modified_by`, `title`, `comments`) o'qib, u yerda jamoa
nomi, universitet nomi yoki a'zo ismi bor-yo'qligini qidiradi.

Bo'sh yoki buzuq fayl **o'qilmaydi** — va o'qilmagan fayl `flagged`
holatiga tushadi, ya'ni hakamga biriktirilmaydi. Repodagi demo memorandumlar
aynan shunday: ular 4 baytlik o'rinbosarlar, chunki seed ularni skanersiz
yaratadi.

Bu yerdagi ikkala fayl **haqiqiy formatda** va metadatasi **ataylab bo'sh**:

```
namuna-memorandum.pdf    →  /Producer: WeasyPrint 69.0    (boshqa hech narsa)
namuna-memorandum.docx   →  dc:creator, dc:title, cp:lastModifiedBy — hammasi bo'sh
```

Ikkalasi ham anonimlik tekshiruvidan `passed` bilan o'tishi jonli yuklash
bilan tasdiqlangan.

## Fayl nomi

Yuklashdan oldin **jamoaning shifri** bilan qayta nomlash kerak — nomda
shifr bo'lishi shart, jamoa yoki OTM nomidan 3 belgidan uzun so'z esa
bo'lmasligi kerak:

```bash
CODE=IDL-2027-A0001
cp namuna-memorandum.pdf  "$CODE-claimant.pdf"
cp namuna-memorandum.docx "$CODE-claimant.docx"
```

Qoida `apps/memorandums/services.py` dagi `_validate_filenames` da.

## Boshqa yuklash joylari

Talaba hujjati, hakam CV'si, e'tiroz dalili — ularga **istalgan**
PDF/DOC/DOCX/JPG/PNG bo'ladi, metadata tekshirilmaydi. Shu fayllarni ham
ishlatsa bo'ladi.

## Qayta yaratish

Fayllar `weasyprint` (PDF) va standart `zipfile` (DOCX) bilan yaratilgan —
qo'shimcha kutubxona kerak emas. Yo'qolsa yoki o'zgartirish kerak bo'lsa,
`web` konteynerida qayta yasash mumkin; DOCX — minimal, lekin to'g'ri
OOXML to'plami (`[Content_Types].xml`, `_rels/.rels`, `docProps/core.xml`,
`word/document.xml`).
