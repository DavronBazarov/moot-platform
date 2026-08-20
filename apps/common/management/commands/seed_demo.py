"""Demo mavsum va boshlang'ich ma'lumotlar (F11 vazifa 99).

Ishlatish:
    python manage.py seed_demo --admin-phone "+998 90 000 00 01" --admin-password <parol>

Ikkita hisob yaratiladi: administrator (`--admin-phone`) va superadministrator
(`--superadmin-phone`) — ikkinchisisiz `/management/settings/` va boshqa
administratorning parolini tiklash ekranlari toza bazada ochilmaydi.

Kirish identifikatori — telefon raqami (email loyihada yo'q,
`docs/tz-chetlashish.md`). Raqam `apps.common.phone` orqali normallashtiriladi,
ya'ni probel/defis bilan yozilgani ham qabul qilinadi.
"""

import secrets
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.common.phone import normalize_uz_phone
from apps.competitions.models import DeadlineType, Season, SeasonDeadline, SeasonStatus
from apps.competitions.services import create_season_with_defaults

DEADLINE_OFFSETS_DAYS = {
    DeadlineType.TEAM_REGISTRATION: 30,
    DeadlineType.JUDGE_REGISTRATION: 30,
    DeadlineType.CASE_RELEASE: 7,
    DeadlineType.CLARIFICATION_QUESTIONS: 45,
    DeadlineType.CLARIFICATIONS_RELEASE: 55,
    DeadlineType.CLAIMANT_MEMORANDUM: 75,
    DeadlineType.RESPONDENT_MEMORANDUM: 75,
    DeadlineType.WRITTEN_EVALUATION: 90,
    DeadlineType.ORAL_ROUNDS: 110,
    DeadlineType.APPEALS: 112,
    DeadlineType.RESULTS_PUBLICATION: 120,
}


class Command(BaseCommand):
    help = "Create the demo season, deadlines, an admin and a superadmin (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--admin-phone", default="+998900000001")
        parser.add_argument("--superadmin-phone", default="+998900000002")
        parser.add_argument("--admin-password", default=None)
        parser.add_argument("--year", type=int, default=2026)

    def handle(self, *args, **options):
        year = options["year"]
        season = Season.objects.filter(year=year).first()
        if season is None:
            season = create_season_with_defaults(
                name=f"International Digital Law Moot {year}",
                year=year,
                slug=f"idlm-{year}",
                status=SeasonStatus.REGISTRATION_OPEN,
                is_current=True,
                description="Inaugural season of the International Digital Law Moot.",
            )
            self.stdout.write(self.style.SUCCESS(f"Season created: {season.name}"))
        else:
            self.stdout.write(f"Season already exists: {season.name}")

        now = timezone.now()
        created = 0
        for dtype, offset in DEADLINE_OFFSETS_DAYS.items():
            _, was_created = SeasonDeadline.objects.get_or_create(
                season=season,
                type=dtype,
                defaults={"ends_at": now + timedelta(days=offset)},
            )
            created += int(was_created)
        self.stdout.write(f"Deadlines ensured ({created} new).")

        # Ikkita hisob: oddiy administrator va superadministrator. Superadmin
        # majburiy — sayt sozlamalari (`is_site_admin`) va boshqa admin'ning
        # parolini tiklash AYNAN shu roldan talab qilinadi, ya'ni usiz toza
        # bazada bu ikki ekranga umuman kirib bo'lmaydi.
        self._ensure_user(
            options,
            option="admin_phone",
            role=Roles.ADMIN,
            first_name="Competition",
            last_name="Admin",
            label="Admin",
        )
        self._ensure_user(
            options,
            option="superadmin_phone",
            role=Roles.SUPERADMIN,
            first_name="Competition",
            last_name="Superadmin",
            label="Superadmin",
        )

        self.stdout.write(self.style.SUCCESS("Demo seed complete."))

    def _ensure_user(self, options, *, option, role, first_name, last_name, label) -> None:
        """Bitta hisobni idempotent yaratadi (parolni faqat yangi hisob uchun chiqaradi)."""
        flag = "--" + option.replace("_", "-")
        try:
            phone = normalize_uz_phone(options[option])
        except ValidationError as exc:
            raise CommandError(f"{flag}: {'; '.join(exc.messages)}") from exc

        if User.objects.filter(phone=phone).exists():
            self.stdout.write(f"{label} user already exists: {phone}")
            return
        password = options["admin_password"] or secrets.token_urlsafe(12)
        User.objects.create_user(
            phone=phone,
            password=password,
            role=role,
            first_name=first_name,
            last_name=last_name,
        )
        shown = password if options["admin_password"] is None else "(sizniki)"
        self.stdout.write(self.style.SUCCESS(f"{label} user created: {phone} / parol: {shown}"))
