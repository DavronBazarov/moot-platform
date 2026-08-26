"""Butun platformani ko'rib chiqish uchun boy demo ma'lumot to'plami.

Har bir sahifada ko'radigan narsa bo'lishi uchun: turli holatdagi jamoalar va
hakamlar, Fabula va izohlar, memorandumlar, yozma va og'zaki baholar, e'tirozlar,
natijalar, sertifikatlar, yangiliklar va audit yozuvlari.

    python manage.py seed_showcase                # mavjudiga qo'shadi
    python manage.py seed_showcase --reset        # avval demo ma'lumotni tozalaydi

DIQQAT: faqat dev/demo muhiti uchun. `--reset` demo mavsumga bog'liq barcha
yozuvlarni o'chiradi.
"""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Roles, User
from apps.common.email import normalize_email
from apps.common.seed import competition, content, participants
from apps.competitions.models import Season

# Faqat demo/dev muhiti uchun umumiy parol — bu buyruq production'da ishlatilmaydi
DEMO_PASSWORD = "MootDemo2026!"  # noqa: S105


class Command(BaseCommand):
    help = "Populate the database with a full, browsable demo dataset."

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=2026)
        parser.add_argument("--admin-email", default="admin@moot.uz")
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Avval shu mavsumning demo ma'lumotlarini o'chirib tashlaydi.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        season = Season.objects.filter(year=options["year"]).first()
        if season is None:
            raise CommandError(
                f"{options['year']} yilgi mavsum topilmadi — avval `seed_demo` ni ishlating."
            )
        try:
            admin_email = normalize_email(options["admin_email"])
        except ValidationError as exc:
            raise CommandError(f"--admin-email: {'; '.join(exc.messages)}") from exc
        admin = User.objects.filter(email=admin_email).first()
        if admin is None:
            admin = User.objects.filter(role=Roles.ADMIN).first()
        if admin is None:
            raise CommandError("Admin foydalanuvchi topilmadi — avval `seed_demo` ni ishlating.")

        if options["reset"]:
            self.stdout.write("Demo ma'lumotlar tozalanmoqda…")
            competition.reset(season)
            participants.reset(season)
            content.reset(season)
        elif participants.demo_people_exist(season):
            # Ishtirokchi seeder'i `<rol>NNNN@demo.moot.invalid` manzillarini qat'iy
            # ishlatadi, ya'ni ikkinchi marta ishga tushirilsa `User.email` dagi
            # noyoblik cheklovi buziladi. Butun buyruq
            # tranzaksiya ichida, demak baza buzilmaydi — lekin xato yarim yo'lda va
            # tushunarsiz chiqadi. Shuning uchun oldindan to'xtatamiz.
            raise CommandError(
                "Bu mavsumda demo ishtirokchilar allaqachon mavjud. "
                "Qayta yaratish uchun `--reset` bilan ishlating."
            )

        self.stdout.write("1/3 Kontent (yangiliklar, hujjatlar, media, homiylar)…")
        content_data = content.seed_content(season, admin)
        self.stdout.write(self.style.SUCCESS(f"    {content_data['summary']}"))

        self.stdout.write("2/3 Ishtirokchilar (OTM, jamoalar, hakamlar)…")
        people = participants.seed_participants(season, admin, password=DEMO_PASSWORD)
        self.stdout.write(self.style.SUCCESS(f"    {people['summary']}"))

        self.stdout.write("3/3 Musobaqa (Fabula, memorandum, baho, natija, sertifikat)…")
        comp = competition.seed_competition(season, admin, people)
        self.stdout.write(self.style.SUCCESS(f"    {comp['summary']}"))

        self._print_accounts(people)

    def _print_accounts(self, people: dict) -> None:
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("Demo hisoblar (parol hammasida bir xil)"))
        self.stdout.write(f"  parol: {DEMO_PASSWORD}")
        self.stdout.write("")
        self.stdout.write("  (kirish identifikatori — email manzili)")
        self.stdout.write("")
        for role, rows in people["accounts"].items():
            self.stdout.write(self.style.MIGRATE_LABEL(f"  {role}"))
            for login_email, note in rows:
                self.stdout.write(f"    {login_email:32} {note}")
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Demo ma'lumotlar tayyor."))
