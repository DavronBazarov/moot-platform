"""Ochiq saytdagi qattiq yozilgan matnni bazaga ko'chiradi.

Matnlar shablonlardan (`templates/public/about.html`, `contact.html`,
`templates/home.html`) va ularning `locale/*/django.po` dagi tarjimalaridan
aynan olingan — sayt birinchi kundanoq uchala tilda to'la ishlaydi va
administrator o'sha matnni endi kod tegmasdan tahrirlay oladi.

HTML markdown ga o'girilgan: `<strong>…</strong>` → `**…**`,
`<a href="…">matn</a>` → `[matn](…)`. Havolalar til prefiksi bilan yoziladi
(`/rules/`, `/ru/rules/`, `/en/rules/`), chunki matn faqat o'sha tilda ko'rinadi.

Idempotent: `update_or_create` bilan yozadi, ya'ni migratsiya qayta yurgizilsa
yoki keyingi muhitga qo'llansa nusxa yaratmaydi.
"""

from django.core.cache import cache
from django.db import migrations

# `SiteSetting.CACHE_KEY` bilan bir xil — tarixiy modelda klass atributi yo'q,
# shuning uchun qiymat shu yerda takrorlanadi.
SITE_SETTING_CACHE_KEY = "content:site_setting"

PAGES = [
    {
        'slug': 'about',
        'title_uz': 'Tanlov haqida',
        'title_ru': 'О конкурсе',
        'title_en': 'About the Competition',
        'body_uz': "**International Digital Law Moot** — Toshkent davlat yuridik universiteti (TDYU) tomonidan tashkil etiladigan rasmiy tanlov bo'lib, u huquq yo'nalishidagi OTMlarning talaba jamoalarini birlashtiradi: jamoalar amaliyotchi va akademik hakamlar hay'ati oldida raqamli huquq bo'yicha faraziy nizoni himoya qiladi.\n\nJamoalar faraziy fabulaning har ikkala tomoni uchun tadqiqot olib boradi va yozma memorandumlar tayyorlaydi, so'ngra o'z pozitsiyalarini jonli og'zaki raundlarda himoya qiladi. Ishlar ikki tomonlama anonim tarzda baholanadi — hakamlar jamoaning nomini yoki OTMini emas, faqat ishtirokchining shifrini ko'radi — shu tariqa har bir dalil faqat mazmuniga ko'ra baholanadi.\n\nTanlovning maqsadi — ishtirokchilarning jadal rivojlanayotgan raqamli va texnologiya huquqi sohasida huquqiy tadqiqot, yozma va og'zaki himoya ko'nikmalarini mustahkamlash hamda yosh yuristlar avlodini turli OTMlar bo'ylab bir-biri bilan bog'lash.\n\nQoidalarning to'liq to'plami bilan [Qoidalar va reglament](/rules/) sahifasida tanishing. Muhim sanalar uchun [Kalendar](/calendar/) sahifasiga qarang.",
        'body_ru': '**International Digital Law Moot** — официальный конкурс, организуемый Ташкентским государственным юридическим университетом (ТГЮУ), который объединяет студенческие команды юридических вузов для состязания по смоделированному спору в сфере цифрового права перед коллегией практикующих и академических судей.\n\nКоманды проводят исследование и готовят письменные меморандумы за обе стороны гипотетической фабулы, затем отстаивают свои позиции в живых устных раундах. Работы оцениваются двойным слепым методом — судьи никогда не видят названия команды или её вуза, только анонимный шифр участника, — чтобы каждый аргумент оценивался строго по существу.\n\nКонкурс призван укрепить навыки участников в правовых исследованиях, письменной и устной юридической аргументации в стремительно развивающейся сфере цифрового и технологического права, а также объединить новое поколение юристов из разных вузов.\n\nПолный свод правил см. на странице [Правила и регламент](/ru/rules/). Ключевые даты — в разделе [Календарь](/ru/calendar/).',
        'body_en': "The **International Digital Law Moot** is an official competition organized by Tashkent State University of Law (TSUL), bringing together student teams from law schools to argue a simulated digital-law dispute before a panel of practicing and academic judges.\n\nTeams research and draft written memorandums for both sides of a hypothetical case, then argue their positions in live oral rounds. Submissions are evaluated double-blind — judges never see a team's name or home institution, only an anonymous participant code — so that every argument is assessed strictly on its merits.\n\nThe competition aims to strengthen participants' skills in legal research, written advocacy and oral argumentation in the fast-evolving field of digital and technology law, and to connect the next generation of lawyers across institutions.\n\nFor the full set of rules, see the [Rules and Regulations](/en/rules/) page. For key dates, see the [Calendar](/en/calendar/).",
    },
    {
        'slug': 'contact',
        'title_uz': 'Aloqa',
        'title_ru': 'Контакты',
        'title_en': 'Contact',
        'body_uz': "Tanlov, ro'yxatdan o'tish yoki qoidalar bo'yicha savollaringiz bormi? Quyidagi ma'lumotlar orqali tashkiliy qo'mita bilan bog'laning.",
        'body_ru': 'Есть вопросы о конкурсе, регистрации или правилах? Свяжитесь с организационным комитетом по указанным ниже контактам.',
        'body_en': 'Questions about the competition, registration or rules? Reach the organizing committee using the details below.',
    },
    {
        'slug': 'faq',
        'title_uz': "Ko'p so'raladigan savollar",
        'title_ru': 'Часто задаваемые вопросы',
        'title_en': 'Frequently Asked Questions',
        'body_uz': "Quyida tanlov, ro'yxatdan o'tish, baholash va sertifikatlar bo'yicha eng ko'p beriladigan savollarga javoblar keltirilgan. Javobni topa olmasangiz, tashkiliy qo'mita bilan bog'laning.",
        'body_ru': 'Ниже собраны ответы на самые частые вопросы о конкурсе, регистрации, оценивании и сертификатах. Если вы не нашли ответ, свяжитесь с организационным комитетом.',
        'body_en': 'Below are answers to the most common questions about the competition, registration, evaluation and certificates. If you cannot find an answer, contact the organizing committee.',
    },
    {
        'slug': 'home-hero',
        'title_uz': 'International Digital Law Moot',
        'title_ru': 'International Digital Law Moot',
        'title_en': 'International Digital Law Moot',
        'body_uz': "Toshkent davlat yuridik universiteti tomonidan tashkil etilgan raqamli huquq bo'yicha xalqaro talabalar tanlovining rasmiy elektron platformasi.",
        'body_ru': 'Официальная электронная платформа международного студенческого конкурса по цифровому праву, организованного Ташкентским государственным юридическим университетом.',
        'body_en': 'Official electronic platform of the international moot competition in digital law, organized by Tashkent State University of Law.',
    },
]

FAQ_ITEMS = [
    {
        'display_order': 10,
        'question_uz': 'Tanlovda kim ishtirok eta oladi?',
        'question_ru': 'Кто может участвовать в конкурсе?',
        'question_en': 'Who can take part in the competition?',
        'answer_uz': "Tanlov huquq yo'nalishida ta'lim olayotgan **talaba jamoalari** uchun mo'ljallangan. Har bir jamoa bitta oliy ta'lim muassasasini ifodalaydi va jamoada mas'ul vakil bo'lishi shart.\n\nAniq talablar — jamoa a'zolari soni, kurs va yosh chegarasi — har bir mavsumning reglamentida belgilanadi. To'liq shartlarni [Qoidalar va reglament](/rules/) sahifasidan o'qing.",
        'answer_ru': 'Конкурс предназначен для **студенческих команд**, обучающихся по юридическим направлениям. Каждая команда представляет одно высшее учебное заведение и должна иметь ответственного представителя.\n\nТочные требования — численность команды, курс и возрастные ограничения — устанавливаются регламентом каждого сезона. Полные условия см. на странице [Правила и регламент](/ru/rules/).',
        'answer_en': "The competition is intended for **student teams** studying law. Each team represents one higher education institution and must have a responsible representative.\n\nThe exact requirements — team size, year of study and age limits — are set by each season's regulations. See the [Rules and Regulations](/en/rules/) page for the full conditions.",
    },
    {
        'display_order': 20,
        'question_uz': "Ro'yxatdan qanday o'tiladi?",
        'question_ru': 'Как зарегистрироваться?',
        'question_en': 'How do we register?',
        'answer_uz': "Jamoa mas'ul vakili «Jamoa ro'yxatdan o'tishi» tugmasi orqali ariza yuboradi, elektron pochtasini tasdiqlaydi va shaxsiy kabinetda jamoa a'zolari hamda murabbiy ma'lumotlarini to'ldiradi.\n\nSo'ngra ariza tashkiliy qo'mita ko'rigidan o'tadi. Natija — tasdiqlash, tuzatish so'rovi yoki rad javobi — elektron pochta orqali yuboriladi va kabinetda ko'rinadi.",
        'answer_ru': 'Ответственный представитель команды подаёт заявку через кнопку «Регистрация команды», подтверждает электронную почту и заполняет данные участников и тренера в личном кабинете.\n\nЗатем заявка проходит проверку организационного комитета. Результат — подтверждение, запрос на исправление или отказ — направляется по электронной почте и отображается в кабинете.',
        'answer_en': 'The team\'s responsible representative submits an application through the "Team Registration" button, confirms their email address and fills in the team members\' and coach\'s details in the dashboard.\n\nThe application is then reviewed by the organizing committee. The outcome — approval, a correction request or rejection — is sent by email and shown in the dashboard.',
    },
    {
        'display_order': 30,
        'question_uz': 'Ishtirok pullikmi?',
        'question_ru': 'Участие платное?',
        'question_en': 'Is there a participation fee?',
        'answer_uz': "Ishtirok to'lovi bo'yicha shartlar har mavsumda alohida belgilanadi va [Qoidalar va reglament](/rules/) sahifasidagi rasmiy hujjatlarda e'lon qilinadi.\n\nTo'lov bilan bog'liq savollarni tashkiliy qo'mitaga yo'llang — [Aloqa](/contact/) sahifasiga qarang.",
        'answer_ru': 'Условия участия по оплате устанавливаются отдельно для каждого сезона и публикуются в официальных документах на странице [Правила и регламент](/ru/rules/).\n\nВопросы, связанные с оплатой, направляйте организационному комитету — см. страницу [Контакты](/ru/contact/).',
        'answer_en': 'Fee conditions are set separately for each season and published in the official documents on the [Rules and Regulations](/en/rules/) page.\n\nPlease direct payment questions to the organizing committee — see the [Contact](/en/contact/) page.',
    },
    {
        'display_order': 40,
        'question_uz': 'Baholash qanday amalga oshiriladi?',
        'question_ru': 'Как проходит оценивание?',
        'question_en': 'How is the evaluation carried out?',
        'answer_uz': "Baholash **ikki tomonlama anonim**: hakam jamoaning nomini ham, ta'lim muassasasini ham ko'rmaydi — faqat `IDL-YYYY-XNNNN` ko'rinishidagi shifrni ko'radi. Jamoa ham o'z ishini kim baholaganini bilmaydi.\n\nYakuniy ball ikki qismdan yig'iladi: **yozma memorandum** va **og'zaki raundlar**. Ularning nisbati va har bir mezon bo'yicha maksimal ball mavsum reglamentida belgilanadi va tanlov boshlanishidan oldin e'lon qilinadi.\n\nBarcha hisob-kitoblar server tomonida bajariladi.",
        'answer_ru': 'Оценивание проводится **двойным слепым методом**: судья не видит ни названия команды, ни учебного заведения — только шифр вида `IDL-YYYY-XNNNN`. Команда, в свою очередь, не знает, кто оценивал её работу.\n\nИтоговый балл складывается из двух частей: **письменный меморандум** и **устные раунды**. Их соотношение и максимальные баллы по каждому критерию определяются регламентом сезона и публикуются до начала конкурса.\n\nВсе расчёты выполняются на стороне сервера.',
        'answer_en': "Evaluation is **double-blind**: a judge sees neither the team's name nor its institution — only an anonymous code of the form `IDL-YYYY-XNNNN`. The team, in turn, does not learn who assessed its work.\n\nThe final score combines two parts: the **written memorandum** and the **oral rounds**. Their weighting and the maximum score for each criterion are set by the season's regulations and published before the competition begins.\n\nAll calculations are performed server-side.",
    },
    {
        'display_order': 50,
        'question_uz': 'Memorandum qanday topshiriladi?',
        'question_ru': 'Как подаётся меморандум?',
        'question_en': 'How is the memorandum submitted?',
        'answer_uz': "Memorandum shaxsiy kabinet orqali fayl sifatida yuklanadi. Har bir yuklash yangi **versiya** sifatida saqlanadi, ya'ni muddat tugagunicha ishni qayta yuklash mumkin — oxirgi versiya hisobga olinadi.\n\nYuklangan har bir fayl avtomatik antivirus tekshiruvidan o'tadi. Hakamga fayl **shifrlangan nom** bilan uzatiladi, ya'ni fayl nomi orqali ham jamoani aniqlab bo'lmaydi.\n\nMuddatlar [Kalendar](/calendar/) sahifasida ko'rsatilgan. Qat'iy muddat o'tgach yuklash yopiladi.",
        'answer_ru': 'Меморандум загружается файлом через личный кабинет. Каждая загрузка сохраняется как новая **версия**, то есть работу можно перезагружать до истечения срока — учитывается последняя версия.\n\nКаждый загруженный файл проходит автоматическую антивирусную проверку. Судье файл передаётся под **обезличенным именем**, поэтому команду нельзя определить и по названию файла.\n\nСроки указаны на странице [Календарь](/ru/calendar/). После жёсткого дедлайна загрузка закрывается.',
        'answer_en': 'The memorandum is uploaded as a file through the team dashboard. Every upload is stored as a new **version**, so the work can be re-uploaded until the deadline — the latest version counts.\n\nEvery uploaded file goes through an automatic virus scan. The file is passed to judges under an **anonymised name**, so the team cannot be identified from the filename either.\n\nDeadlines are listed on the [Calendar](/en/calendar/) page. Uploading closes once a hard deadline passes.',
    },
    {
        'display_order': 60,
        'question_uz': "Fabula bo'yicha savol berish mumkinmi?",
        'question_ru': 'Можно ли задать вопрос по фабуле?',
        'question_en': 'Can we ask questions about the case?',
        'answer_uz': "Ha. Fabula e'lon qilingandan so'ng belgilangan muddat ichida jamoalar aniqlashtirish savollarini yuborishi mumkin.\n\nSavollar tashkiliy qo'mita tomonidan ko'rib chiqiladi va **rasmiy izohlar to'plami** sifatida barcha jamoalarga bir vaqtda e'lon qilinadi — hech bir jamoa boshqasidan oldin javob olmaydi.\n\nE'lon qilingan izohlar [Aniqlashtirishlar](/clarifications/) sahifasida ochiq turadi va fabulaning ajralmas qismi hisoblanadi.",
        'answer_ru': 'Да. В течение установленного срока после публикации фабулы команды могут направлять уточняющие вопросы.\n\nВопросы рассматриваются организационным комитетом и публикуются для всех команд одновременно в виде **официального пакета разъяснений** — ни одна команда не получает ответ раньше других.\n\nОпубликованные разъяснения доступны на странице [Разъяснения](/ru/clarifications/) и считаются неотъемлемой частью фабулы.',
        'answer_en': 'Yes. Within a set window after the case is published, teams may submit clarification questions.\n\nQuestions are reviewed by the organizing committee and published to all teams at once as an **official clarification batch** — no team receives an answer before the others.\n\nPublished clarifications are available on the [Clarifications](/en/clarifications/) page and form an integral part of the case.',
    },
    {
        'display_order': 70,
        'question_uz': "Og'zaki raundlar qanday o'tkaziladi?",
        'question_ru': 'Как проходят устные раунды?',
        'question_en': 'How are the oral rounds run?',
        'answer_uz': "Har bir raundda jamoalar o'z pozitsiyalarini hakamlar hay'ati oldida himoya qiladi. Chiqish vaqti **server tomonidagi taymer** bilan boshqariladi — vaqt hisobi barcha ishtirokchilar uchun bir xil va ishtirokchi qurilmasiga bog'liq emas.\n\nRaund jadvali, joyi yoki onlayn havolasi shaxsiy kabinetda e'lon qilinadi. Bosqichlar va juftlash tartibi mavsum reglamentida belgilanadi.\n\nHakamlar ham bu yerda faqat shifrni ko'radi — anonimlik og'zaki raundlarda ham saqlanadi.",
        'answer_ru': 'В каждом раунде команды отстаивают свои позиции перед составом судей. Время выступления контролируется **серверным таймером** — отсчёт одинаков для всех участников и не зависит от устройства участника.\n\nРасписание раунда, место проведения или ссылка на онлайн-заседание публикуются в личном кабинете. Этапы и порядок жеребьёвки определяются регламентом сезона.\n\nСудьи и здесь видят только шифр — анонимность сохраняется и в устных раундах.',
        'answer_en': "In each round, teams argue their positions before a panel of judges. Speaking time is controlled by a **server-side timer** — the count is identical for every participant and does not depend on the participant's device.\n\nThe round schedule, venue or online link is published in the team dashboard. Stages and pairing order are set by the season's regulations.\n\nJudges here, too, see only the anonymous code — anonymity is preserved in the oral rounds as well.",
    },
    {
        'display_order': 80,
        'question_uz': "Natijaga e'tiroz bildirish mumkinmi?",
        'question_ru': 'Можно ли подать апелляцию на результат?',
        'question_en': 'Can we appeal a result?',
        'answer_uz': "Ha. Jamoa belgilangan muddat ichida shaxsiy kabinet orqali e'tiroz yuborishi mumkin. E'tirozga dalil sifatida hujjat biriktirish mumkin.\n\nE'tiroz tashkiliy qo'mita tomonidan ko'rib chiqiladi, qaror asoslantirilgan holda kabinetda e'lon qilinadi. Barcha bosqichlar audit jurnalida qayd etiladi.\n\nTopshirilgan bahoni hakamning o'zi o'zgartira olmaydi — faqat administrator sabab ko'rsatib qayta ochishi mumkin.",
        'answer_ru': 'Да. В установленный срок команда может подать апелляцию через личный кабинет. К апелляции можно приложить документ в качестве доказательства.\n\nАпелляция рассматривается организационным комитетом, мотивированное решение публикуется в кабинете. Все этапы фиксируются в журнале аудита.\n\nПоданную оценку сам судья изменить не может — только администратор вправе открыть её повторно с указанием причины.',
        'answer_en': 'Yes. Within the set period a team may submit an appeal through its dashboard. Supporting documents may be attached as evidence.\n\nThe appeal is reviewed by the organizing committee and a reasoned decision is published in the dashboard. Every step is recorded in the audit log.\n\nA submitted evaluation cannot be changed by the judge — only an administrator may reopen it, stating a reason.',
    },
    {
        'display_order': 90,
        'question_uz': 'Sertifikat beriladimi va uni qanday tekshirish mumkin?',
        'question_ru': 'Выдаётся ли сертификат и как его проверить?',
        'question_en': 'Are certificates issued, and how can they be verified?',
        'answer_uz': "Ha. Tanlov yakunlangach ishtirokchilarga va g'oliblarga elektron sertifikat beriladi. Sertifikat shaxsiy kabinetdan yuklab olinadi.\n\nHar bir sertifikatda **noyob tekshirish kodi** va QR-kod bo'ladi. Uchinchi shaxs — masalan ish beruvchi yoki universitet — sertifikatning haqiqiyligini [sertifikatni tekshirish](/certificates/verify/) sahifasida kod orqali mustaqil tasdiqlashi mumkin.",
        'answer_ru': 'Да. По завершении конкурса участникам и победителям выдаётся электронный сертификат. Сертификат загружается из личного кабинета.\n\nНа каждом сертификате есть **уникальный код проверки** и QR-код. Третья сторона — например работодатель или университет — может самостоятельно подтвердить подлинность сертификата по коду на странице [проверки сертификата](/ru/certificates/verify/).',
        'answer_en': "Yes. After the competition ends, participants and winners receive an electronic certificate, downloadable from the dashboard.\n\nEach certificate carries a **unique verification code** and a QR code. A third party — an employer or a university, for example — can independently confirm the certificate's authenticity by code on the [certificate verification](/en/certificates/verify/) page.",
    },
    {
        'display_order': 100,
        'question_uz': 'Sayt qaysi tillarda ishlaydi?',
        'question_ru': 'На каких языках работает сайт?',
        'question_en': 'What languages does the site support?',
        'answer_uz': "Sayt uch tilda ishlaydi: **o'zbek** (asosiy), **rus** va **ingliz**. Tilni yuqoridagi til almashtirgichi orqali o'zgartirishingiz mumkin — tanlov keyingi tashriflaringizda ham saqlanadi.\n\nTanlovning ish tili va memorandumlar qaysi tilda topshirilishi mavsum reglamentida alohida belgilanadi va sayt interfeysi tilidan mustaqil.",
        'answer_ru': 'Сайт работает на трёх языках: **узбекский** (основной), **русский** и **английский**. Язык можно изменить переключателем в верхней части страницы — выбор сохранится и при следующих посещениях.\n\nРабочий язык конкурса и язык подачи меморандумов определяются регламентом сезона отдельно и не зависят от языка интерфейса сайта.',
        'answer_en': "The site is available in three languages: **Uzbek** (primary), **Russian** and **English**. You can change the language with the switcher at the top of the page — your choice is remembered on later visits.\n\nThe competition's working language and the language in which memorandums are submitted are set separately by the season's regulations and are independent of the site's interface language.",
    },
]

SITE_SETTING = {
    'organizer_name_uz': 'Toshkent davlat yuridik universiteti',
    'organizer_name_ru': 'Ташкентский государственный юридический университет',
    'organizer_name_en': 'Tashkent State University of Law',
    'address_uz': "Toshkent davlat yuridik universiteti, Toshkent, O'zbekiston",
    'address_ru': 'Ташкентский государственный юридический университет, Ташкент, Узбекистан',
    'address_en': 'Tashkent State University of Law, Tashkent, Uzbekistan',
    'contact_email': 'moot@tsul.uz',
}


def seed_pages(apps, schema_editor):
    SitePage = apps.get_model("content", "SitePage")
    FaqItem = apps.get_model("content", "FaqItem")
    SiteSetting = apps.get_model("content", "SiteSetting")

    for page in PAGES:
        SitePage.objects.update_or_create(slug=page["slug"], defaults=_without(page, "slug"))

    for item in FAQ_ITEMS:
        FaqItem.objects.update_or_create(
            display_order=item["display_order"], defaults=_without(item, "display_order")
        )

    # Yagona yozuv: mavjud bo'lsa tegilmaydi (admin kiritgan qiymat ustidan yozilmasin).
    if not SiteSetting.objects.exists():
        SiteSetting.objects.create(**SITE_SETTING)

    cache.delete(SITE_SETTING_CACHE_KEY)


def unseed_pages(apps, schema_editor):
    """Rollback: aynan shu migratsiya yaratgan yozuvlarni olib tashlaydi."""
    apps.get_model("content", "SitePage").objects.filter(
        slug__in=[page["slug"] for page in PAGES]
    ).delete()
    apps.get_model("content", "FaqItem").objects.filter(
        display_order__in=[item["display_order"] for item in FAQ_ITEMS]
    ).delete()
    apps.get_model("content", "SiteSetting").objects.filter(
        organizer_name_uz=SITE_SETTING["organizer_name_uz"]
    ).delete()

    cache.delete(SITE_SETTING_CACHE_KEY)


def _without(data: dict, key: str) -> dict:
    return {name: value for name, value in data.items() if name != key}


class Migration(migrations.Migration):
    dependencies = [
        ("content", "0004_site_pages_faq_settings"),
    ]

    operations = [
        migrations.RunPython(seed_pages, unseed_pages),
    ]
