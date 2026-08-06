"""Demo mavsum va boshlang'ich ma'lumotlar (F11 vazifa 99).

Ishlatish:
    python manage.py seed_demo --admin-email admin@idlmoot.uz --admin-password <parol>
"""

import secrets
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import Roles, User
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
    help = "Create the demo season, deadlines and an admin user (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--admin-email", default="admin@idlmoot.local")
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

        email = options["admin_email"]
        if not User.objects.filter(email=email).exists():
            password = options["admin_password"] or secrets.token_urlsafe(12)
            user = User.objects.create_user(
                email=email,
                password=password,
                role=Roles.ADMIN,
                first_name="Competition",
                last_name="Admin",
            )
            user.mark_email_verified()
            shown = password if options["admin_password"] is None else "(sizniki)"
            self.stdout.write(
                self.style.SUCCESS(f"Admin user created: {email} / parol: {shown}")
            )
        else:
            self.stdout.write(f"Admin user already exists: {email}")

        self.stdout.write(self.style.SUCCESS("Demo seed complete."))
