"""Demo participants for the public showcase: universities, teams, judges.

Populates :mod:`apps.institutions`, :mod:`apps.teams` and :mod:`apps.judges` for one
:class:`~apps.competitions.models.Season` so that every review/management screen has
something realistic in every status. All status transitions go through
``apps.teams.services`` / ``apps.judges.services`` so the state machine, anonymous-code
assignment and audit log behave exactly as they would for a real applicant.

    from apps.common.seed import participants
    participants.reset(season)
    participants.seed_participants(season, admin, password="MootDemo2026!")

DIQQAT: faqat dev/demo muhiti uchun.

Idempotency note: unlike ``content.py``, these models have no single season FK to key
off (``JudgeProfile`` has none at all), so :func:`reset` identifies "its own" rows by
the e-mail domain every address in this module carries — ``@demo.moot.invalid``
(:data:`DEMO_EMAIL_SUFFIX`) — scoped to ``season`` wherever the model allows it (teams).
Universities are only removed once no team, in any season, still references them.

Nega aynan domen (avval bu telefon prefiksi edi): ``.invalid`` — RFC 2606 bo'yicha
band qilingan, hech qachon hal bo'lmaydigan TLD. Ya'ni (a) demo hisobga haqiqiy xat
hech qachon ketmaydi, (b) :func:`reset` haqiqiy administratorni ADASHIB o'chira
olmaydi: butun domen bizniki, holbuki ``+99890123…`` prefiksi nazariy jihatdan
haqiqiy raqamga to'g'ri kelishi mumkin edi. Loyihada uchta ajratilgan makon:

    testlar        ``@example.test``
    demo           ``@demo.moot.invalid``   <- shu modul
    admin CLI      ``@moot.uz``
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from django.core.files.base import ContentFile
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.institutions.models import Institution
from apps.judges import services as judge_services
from apps.judges.models import (
    ConflictDeclaration,
    DeclarationType,
    ExpertiseArea,
    JudgeAvailability,
    JudgeDocument,
    JudgeExpertise,
    JudgeProfile,
    JudgeStatus,
)
from apps.teams import services as team_services
from apps.teams.models import (
    ChangeRequestStatus,
    Coach,
    StudyLevel,
    Team,
    TeamChangeRequest,
    TeamMember,
    TeamStatus,
)

if TYPE_CHECKING:
    from apps.competitions.models import Season

# Demo manzillar: `<teg><indeks:04d>@demo.moot.invalid`. Rolni teg ajratadi,
# butun domen esa :func:`reset` ning yagona kaliti — band qilingan `.invalid`
# TLD tufayli haqiqiy hisob bu domenga hech qachon tushmaydi.
DEMO_DOMAIN = "demo.moot.invalid"
DEMO_EMAIL_SUFFIX = f"@{DEMO_DOMAIN}"

REP_TAG = "rep"
COACH_TAG = "coach"
JUDGE_TAG = "judge"
MEMBER_TAG = "member"
TEAM_TAG = "team"

# --------------------------------------------------------------------------- universities

# key, official name, country, city — 6 required by the brief plus 4 extra so every
# team below gets its own university (validate_university_limit defaults to 1/season).
INSTITUTIONS = [
    ("tdyu", "Tashkent State University of Law (TDYU)", "Uzbekistan", "Tashkent"),
    ("uwl", "University of World Languages", "Uzbekistan", "Tashkent"),
    ("tiu", "Tashkent International University", "Uzbekistan", "Tashkent"),
    ("wiut", "Westminster International University in Tashkent", "Uzbekistan", "Tashkent"),
    ("kaznu", "Al-Farabi Kazakh National University", "Kazakhstan", "Almaty"),
    ("kngu", "Kyrgyz National University named after Jusup Balasagyn", "Kyrgyzstan", "Bishkek"),
    ("tnu", "Tajik National University", "Tajikistan", "Dushanbe"),
    ("enu", "L.N. Gumilyov Eurasian National University", "Kazakhstan", "Astana"),
    ("auca", "American University of Central Asia", "Kyrgyzstan", "Bishkek"),
    ("samsu", "Samarkand State University", "Uzbekistan", "Samarkand"),
]

# --------------------------------------------------------------------------------- teams

TEAM_SPECS = [
    {
        "institution": "tdyu",
        "rep": ("Otabek", "Yusupov"),
        "name": "Tashkent Cyber Advocates",
        "status": TeamStatus.APPROVED,
        "consent": True,
        "members": [
            ("Diyorbek", "Karimov", StudyLevel.BACHELOR, 2),
            ("Madina", "Yusupova", StudyLevel.BACHELOR, 3),
            ("Javlon", "Tursunov", StudyLevel.MASTER, 1),
        ],
        "coach": ("Nodira", "Rashidova", "Associate Professor"),
        "foreign": False,
    },
    {
        "institution": "uwl",
        "rep": ("Shahnoza", "Ibragimova"),
        "name": "Silk Route Legal Minds",
        "status": TeamStatus.APPROVED,
        "consent": True,
        "members": [
            ("Aziza", "Nematova", StudyLevel.BACHELOR, 3),
            ("Sherzod", "Abdullayev", StudyLevel.BACHELOR, 3),
        ],
        "coach": ("Bekzod", "Yoldashev", "Senior Lecturer"),
        "foreign": False,
    },
    {
        "institution": "tiu",
        "rep": ("Kamoliddin", "Sattorov"),
        "name": "Digital Themis",
        "status": TeamStatus.APPROVED,
        "consent": True,
        "members": [
            ("Dilnoza", "Xolmatova", StudyLevel.BACHELOR, 4),
            ("Sardor", "Ergashev", StudyLevel.BACHELOR, 4),
            ("Feruza", "Islomova", StudyLevel.MASTER, 1),
        ],
        "coach": ("Otabek", "Mirzayev", "Lecturer"),
        "foreign": False,
    },
    {
        "institution": "wiut",
        "rep": ("Ziyoda", "Ahmedova"),
        "name": "Westminster Codebreakers",
        "status": TeamStatus.APPROVED,
        "consent": True,
        "members": [
            ("Kamila", "Nazarova", StudyLevel.BACHELOR, 2),
            ("Jasur", "Toshpulatov", StudyLevel.BACHELOR, 3),
            ("Zarina", "Abdurahimova", StudyLevel.BACHELOR, 3),
            ("Bobur", "Saidov", StudyLevel.MASTER, 2),
        ],
        "coach": ("Gulnora", "Yusupova", "Assistant Professor"),
        "foreign": False,
    },
    {
        "institution": "kaznu",
        "rep": ("Yerbol", "Tashkenov"),
        "name": "Almaty Data Guardians",
        "status": TeamStatus.SUBMITTED,
        "consent": True,
        "members": [
            ("Aigerim", "Bekova", StudyLevel.BACHELOR, 3),
            ("Nurlan", "Zhaksybekov", StudyLevel.BACHELOR, 3),
            ("Dana", "Serikova", StudyLevel.MASTER, 1),
        ],
        "coach": ("Yerlan", "Amanov", "Senior Lecturer"),
        "foreign": True,
    },
    {
        "institution": "kngu",
        "rep": ("Bermet", "Osmonova"),
        "name": "Ala-Too Jurists",
        "status": TeamStatus.UNDER_REVIEW,
        "consent": True,
        "members": [
            ("Aidana", "Toktogulova", StudyLevel.BACHELOR, 2),
            ("Bakyt", "Isakov", StudyLevel.BACHELOR, 3),
        ],
        "coach": ("Cholpon", "Sadykova", "Associate Professor"),
        "foreign": True,
    },
    {
        "institution": "tnu",
        "rep": ("Firuz", "Nazarov"),
        "name": "Vakhsh Valley Advocates",
        "status": TeamStatus.NEEDS_CORRECTION,
        "consent": True,
        "correction_comment": (
            "The uploaded student certificate for Dilshod Nazarov is illegible. Please "
            "re-upload a clear scan (PDF or JPG) confirming current enrollment before "
            "resubmitting the application."
        ),
        "members": [
            ("Farrukh", "Rahimov", StudyLevel.BACHELOR, 3),
            ("Shahnoza", "Karimova", StudyLevel.BACHELOR, 3),
            ("Dilshod", "Nazarov", StudyLevel.MASTER, 1),
        ],
        "coach": ("Manija", "Yusupova", "Lecturer"),
        "foreign": True,
    },
    {
        "institution": "enu",
        "rep": ("Yerbolat", "Serikbayev"),
        "name": "Steppe Legal Circuit",
        "status": TeamStatus.DRAFT,
        "consent": False,
        "members": [
            ("Aliya", "Mukhametova", StudyLevel.BACHELOR, 2),
            ("Yerkin", "Dzhaksybekov", StudyLevel.BACHELOR, 2),
        ],
        "coach": ("Talgat", "Nurpeisov", "Lecturer"),
        "foreign": True,
    },
    {
        "institution": "auca",
        "rep": ("Nurbek", "Adylov"),
        "name": "AUCA Trailblazers",
        "status": TeamStatus.REJECTED,
        "consent": True,
        "rejection_reason": (
            "Two of the three declared students are already registered with another "
            "team this season, and no eligible replacements were provided by the "
            "registration deadline."
        ),
        "members": [
            ("Aizhan", "Toktosunova", StudyLevel.BACHELOR, 3),
            ("Kanat", "Beishenov", StudyLevel.BACHELOR, 3),
            ("Nurgul", "Sadyrova", StudyLevel.BACHELOR, 2),
        ],
        "coach": ("Gulmira", "Osmonova", "Senior Lecturer"),
        "foreign": True,
    },
    {
        "institution": "samsu",
        "rep": ("Rustam", "Xolikov"),
        "name": "Registan Legal Team",
        "status": TeamStatus.SUBMITTED,
        "consent": True,
        "members": [
            ("Shaxzod", "Qodirov", StudyLevel.BACHELOR, 2),
            ("Nilufar", "Ergasheva", StudyLevel.BACHELOR, 3),
            ("Umidjon", "Nabiyev", StudyLevel.MASTER, 1),
        ],
        "coach": ("Feruza", "Tillayeva", "Lecturer"),
        "foreign": False,
    },
]

# -------------------------------------------------------------------------------- judges

JUDGE_SPECS = [
    {
        "slug": "judge1",
        "name": ("Sarvar", "Matyakubov"),
        "organization": "Tashkent State University of Law",
        "position": "Associate Professor of IT Law",
        "country": "Uzbekistan",
        "years": 12,
        "languages": "Uzbek, Russian, English",
        "bio": (
            "Teaches digital and information law at TDYU and has served on the drafting "
            "committee for two national data-protection bills."
        ),
        "expertise": [ExpertiseArea.DIGITAL_LAW, ExpertiseArea.INTERNATIONAL_LAW],
        "status": JudgeStatus.APPROVED,
    },
    {
        "slug": "judge2",
        "name": ("Aliya", "Nurlanovna"),
        "organization": "International Arbitration Chamber of Central Asia",
        "position": "Counsel",
        "country": "Kazakhstan",
        "years": 15,
        "languages": "Kazakh, Russian, English",
        "bio": "Represents clients in cross-border commercial arbitration seated in Almaty.",
        "expertise": [ExpertiseArea.ARBITRATION],
        "status": JudgeStatus.APPROVED,
    },
    {
        "slug": "judge3",
        "name": ("Aiperi", "Dzhumabekova"),
        "organization": "Dentons Central Asia",
        "position": "Senior Associate",
        "country": "Kyrgyzstan",
        "years": 9,
        "languages": "Kyrgyz, Russian, English",
        "bio": "Advises technology and telecom clients on cross-border regulatory matters.",
        "expertise": [ExpertiseArea.INTERNATIONAL_LAW, ExpertiseArea.COMMERCIAL_LAW],
        "status": JudgeStatus.APPROVED,
    },
    {
        "slug": "judge4",
        "name": ("Parvina", "Rahmonova"),
        "organization": "Personal Data Protection Agency",
        "position": "Legal Expert",
        "country": "Tajikistan",
        "years": 7,
        "languages": "Tajik, Russian, English",
        "bio": "Reviews cross-border data transfer applications and enforcement cases.",
        "expertise": [ExpertiseArea.DATA_PROTECTION],
        "status": JudgeStatus.APPROVED,
    },
    {
        "slug": "judge5",
        "name": ("Islom", "Bekchanov"),
        "organization": "IP Chamber of Uzbekistan",
        "position": "Patent Attorney",
        "country": "Uzbekistan",
        "years": 10,
        "languages": "Uzbek, English",
        "bio": "Handles software and algorithm patent disputes before national IP bodies.",
        "expertise": [ExpertiseArea.IP_LAW],
        "status": JudgeStatus.UNDER_REVIEW,
    },
    {
        "slug": "judge6",
        "name": ("Damira", "Kenzhebekova"),
        "organization": "Kazakhstan Bar Association",
        "position": "Advocate",
        "country": "Kazakhstan",
        "years": 6,
        "languages": "Kazakh, Russian",
        "bio": "Commercial litigation practice with a focus on platform and marketplace disputes.",
        "expertise": [ExpertiseArea.COMMERCIAL_LAW],
        "status": JudgeStatus.SUBMITTED,
    },
    {
        "slug": "judge7",
        "name": ("Jasurbek", "Ne'matov"),
        "organization": "Tashkent International University",
        "position": "Lecturer",
        "country": "Uzbekistan",
        "years": 3,
        "languages": "Uzbek, English",
        "bio": "Early-career academic specializing in cybersecurity regulation.",
        "expertise": [ExpertiseArea.DIGITAL_LAW],
        "status": JudgeStatus.DRAFT,
    },
    {
        "slug": "judge8",
        "name": ("Elmira", "Toichubekova"),
        "organization": "Bishkek International Arbitration Centre",
        "position": "Arbitrator",
        "country": "Kyrgyzstan",
        "years": 18,
        "languages": "Kyrgyz, Russian, English",
        "bio": "Sits as arbitrator in regional commercial disputes; on leave pending an inquiry.",
        "expertise": [ExpertiseArea.ARBITRATION],
        "status": JudgeStatus.SUSPENDED,
        "suspend_reason": (
            "A conflict-of-interest complaint was raised by a participating team after "
            "assignments were published; suspended pending the Organizing Committee's review."
        ),
    },
]


def _pdf(name: str, label: str) -> ContentFile:
    """Small, real (but content-empty) PDF — passes extension/size validators."""
    body = f"%PDF-1.4\n% Demo file for {label} — generated by seed_showcase.\n%%EOF\n"
    return ContentFile(body.encode(), name=name)


def _email(tag: str, index: int) -> str:
    """Demo manzil: `<tag><index:04d>@demo.moot.invalid` — masalan `rep0001@…`.

    DOIM kichik harfda: `User` dagi `user_email_is_lowercase` CheckConstraint aks
    holda qatorni DB darajasida rad etadi. Manzil `apps.common.email` dan
    o'tkazilmaydi ham — bu yerda hosil bo'lgan satr allaqachon normal ko'rinishda.

    Domen — :func:`reset` ning yagona kaliti: shu suffiksi yo'q hisob demo
    ma'lumot hisoblanmaydi va hech qachon o'chirilmaydi.
    """
    return f"{tag}{index:04d}{DEMO_EMAIL_SUFFIX}"


def demo_people_exist(season: Season) -> bool:
    """Whether this season already carries seeded participants.

    The seeder hands out predictable e-mail addresses, so running it twice hits the
    unique constraint on ``User.email`` half-way through. Callers check this first
    and stop with a readable message instead.
    """
    return (
        Team.objects.filter(
            season=season, representative_user__email__endswith=DEMO_EMAIL_SUFFIX
        ).exists()
        or User.objects.filter(role=Roles.JUDGE, email__endswith=DEMO_EMAIL_SUFFIX).exists()
    )


def reset(season: Season) -> None:
    """Remove this season's demo universities/teams/judges and their user accounts.

    Team representatives are scoped by ``season`` *and* the ``@demo.moot.invalid``
    address domain; ``JudgeProfile`` carries no season FK at all, so demo judges are
    identified purely by that domain (plus ``role=JUDGE``, belt and braces).
    Universities are only deleted once no team, in any season, still references them.
    """
    demo_teams = Team.objects.filter(
        season=season, representative_user__email__endswith=DEMO_EMAIL_SUFFIX
    )
    institution_ids = list(
        demo_teams.exclude(institution=None).values_list("institution_id", flat=True).distinct()
    )
    rep_ids = list(demo_teams.values_list("representative_user_id", flat=True))
    # Cascades: Team -> TeamMember, Coach, TeamChangeRequest.
    User.objects.filter(id__in=rep_ids).delete()
    # Cascades: JudgeProfile -> JudgeExpertise, JudgeDocument, JudgeAvailability,
    # ConflictDeclaration.
    User.objects.filter(role=Roles.JUDGE, email__endswith=DEMO_EMAIL_SUFFIX).delete()
    for institution in Institution.objects.filter(id__in=institution_ids):
        if not institution.teams.exists():
            institution.delete()


def _seed_institutions() -> dict[str, Institution]:
    return {
        key: Institution.get_or_create_by_name(name, country=country, city=city)
        for key, name, country, city in INSTITUTIONS
    }


def _advance_team(team: Team, rep: User, admin: User, status: str, spec: dict) -> None:
    """Drive ``team`` through ``apps.teams.services`` up to the requested ``status``."""
    if status == TeamStatus.DRAFT:
        return
    team_services.submit_team(team, actor=rep)
    if status == TeamStatus.SUBMITTED:
        return
    team_services.start_review(team, actor=admin)
    if status == TeamStatus.UNDER_REVIEW:
        return
    if status == TeamStatus.NEEDS_CORRECTION:
        team_services.return_for_correction(team, actor=admin, comment=spec["correction_comment"])
    elif status == TeamStatus.APPROVED:
        team_services.approve_team(team, actor=admin)
    elif status == TeamStatus.REJECTED:
        team_services.reject_team(team, actor=admin, reason=spec["rejection_reason"])


def _seed_team(
    spec: dict,
    index: int,
    season: Season,
    admin: User,
    institutions: dict[str, Institution],
    password: str,
) -> Team:
    rep_first, rep_last = spec["rep"]
    rep = User.objects.create_user(
        email=_email(REP_TAG, index),
        password=password,
        role=Roles.TEAM,
        first_name=rep_first,
        last_name=rep_last,
        # Demo hisob tasdiqlangan holda tug'iladi: tasdiqlanmagan manzil ariza
        # topshirishni to'sadi (FR-AUTH-002), ya'ni quyidagi `submit_team`
        # umuman ishlamas edi.
        email_verified_at=timezone.now(),
    )

    team = Team.objects.create(
        season=season,
        institution=institutions[spec["institution"]],
        name=spec["name"],
        representative_user=rep,
        contact_email=_email(TEAM_TAG, index),
        consent_confirmed=spec["consent"],
    )

    for position, (first, last, study_level, course) in enumerate(spec["members"], start=1):
        slug = f"{first}.{last}".lower().replace(" ", "")
        member = TeamMember.objects.create(
            team=team,
            first_name=first,
            last_name=last,
            # FR-TEAM-005 aynan shu manzil bo'yicha ishlaydi (`Lower("email")`,
            # mavsum kesimida), ya'ni butun demo bazada takrorlanmasligi shart —
            # indeks jamoa + o'rindan yig'iladi: `member0011`, `member0012`, …
            email=_email(MEMBER_TAG, index * 10 + position),
            study_level=study_level,
            course=course,
            student_document=_pdf(f"{slug}-student-id.pdf", f"{first} {last} — student ID"),
        )
        if spec["foreign"]:
            member.translated_document = _pdf(
                f"{slug}-translation.pdf", f"{first} {last} — certified translation"
            )
            member.save(update_fields=["translated_document", "updated_at"])

    coach_first, coach_last, coach_position = spec["coach"]
    Coach.objects.create(
        team=team,
        first_name=coach_first,
        last_name=coach_last,
        position=coach_position,
        institution=institutions[spec["institution"]].name,
        email=_email(COACH_TAG, index),
    )

    _advance_team(team, rep, admin, spec["status"], spec)
    return team


def _advance_judge(
    profile: JudgeProfile, actor: User, admin: User, status: str, spec: dict
) -> None:
    """Drive ``profile`` through ``apps.judges.services`` up to the requested ``status``."""
    if status == JudgeStatus.DRAFT:
        return
    judge_services.submit_application(profile, actor=actor)
    if status == JudgeStatus.SUBMITTED:
        return
    judge_services.start_review(profile, actor=admin)
    if status == JudgeStatus.UNDER_REVIEW:
        return
    judge_services.approve_judge(profile, actor=admin)
    if status == JudgeStatus.APPROVED:
        return
    if status == JudgeStatus.SUSPENDED:
        judge_services.suspend_judge(profile, actor=admin, reason=spec["suspend_reason"])
    elif status == JudgeStatus.REJECTED:
        judge_services.reject_judge(profile, actor=admin, reason=spec.get("rejection_reason", ""))


def _seed_judge(spec: dict, index: int, admin: User, password: str) -> JudgeProfile:
    first, last = spec["name"]
    user = User.objects.create_user(
        email=_email(JUDGE_TAG, index),
        password=password,
        role=Roles.JUDGE,
        first_name=first,
        last_name=last,
        email_verified_at=timezone.now(),
    )

    profile = JudgeProfile.objects.create(
        user=user,
        organization=spec["organization"],
        position=spec["position"],
        country=spec["country"],
        years_of_experience=spec["years"],
        biography=spec["bio"],
        languages=spec["languages"],
    )
    for area in spec["expertise"]:
        JudgeExpertise.objects.create(judge=profile, area=area)

    now = timezone.now()
    JudgeAvailability.objects.create(
        judge=profile,
        start_at=now + timedelta(days=60),
        end_at=now + timedelta(days=60, hours=8),
        note="Preferred slot — oral rounds, day 1",
    )
    JudgeAvailability.objects.create(
        judge=profile,
        start_at=now + timedelta(days=61),
        end_at=now + timedelta(days=61, hours=4),
        available=False,
        note="Unavailable — travel",
    )

    slug = spec["slug"]
    verified = (
        JudgeDocument.VerificationStatus.VERIFIED
        if spec["status"] in (JudgeStatus.APPROVED, JudgeStatus.SUSPENDED)
        else JudgeDocument.VerificationStatus.PENDING
    )
    JudgeDocument.objects.create(
        judge=profile,
        document_type=JudgeDocument.DocumentType.CV,
        file=_pdf(f"{slug}-cv.pdf", f"{first} {last} — CV"),
        verification_status=verified,
    )
    JudgeDocument.objects.create(
        judge=profile,
        document_type=JudgeDocument.DocumentType.DIPLOMA,
        file=_pdf(f"{slug}-diploma.pdf", f"{first} {last} — diploma"),
    )

    _advance_judge(profile, user, admin, spec["status"], spec)
    return profile


def _seed_conflict_declarations(
    season: Season, judges_by_slug: dict[str, JudgeProfile], institutions: dict[str, Institution]
) -> list[ConflictDeclaration]:
    """At least one judge must be unable to evaluate their own university's team."""
    conflicted = judges_by_slug["judge1"]  # organization == TDYU
    with_conflict = ConflictDeclaration.objects.create(
        season=season,
        judge=conflicted,
        institution=institutions["tdyu"],
        declaration_type=DeclarationType.INSTITUTION,
        has_conflict=True,
        details=(
            "Currently employed as Associate Professor at Tashkent State University of Law "
            "(TDYU); cannot impartially evaluate that university's team this season."
        ),
    )
    judge_services.confirm_declaration(with_conflict, actor=conflicted.user)

    clean = judges_by_slug["judge2"]
    without_conflict = ConflictDeclaration.objects.create(
        season=season,
        judge=clean,
        declaration_type=DeclarationType.SEASON,
        has_conflict=False,
        details="No known conflicts of interest with any participating team or university.",
    )
    judge_services.confirm_declaration(without_conflict, actor=clean.user)
    return [with_conflict, without_conflict]


def _seed_change_requests(teams_by_name: dict[str, Team], admin: User) -> list[TeamChangeRequest]:
    """1-2 post-approval composition change requests (FR-TEAM-009)."""
    pending_team = teams_by_name["Tashkent Cyber Advocates"]
    pending = TeamChangeRequest.objects.create(
        team=pending_team,
        requested_by=pending_team.representative_user,
        description=(
            "Requesting to replace team member Javlon Tursunov, who has withdrawn for "
            "medical reasons, with a substitute student. Supporting documents attached."
        ),
        document=_pdf("change-request-medical-note.pdf", "medical withdrawal note"),
    )

    decided_team = teams_by_name["Silk Route Legal Minds"]
    decided = TeamChangeRequest.objects.create(
        team=decided_team,
        requested_by=decided_team.representative_user,
        description=(
            "Requesting to add a fourth team member, Umida Rasulova, who joined the "
            "course after the original registration."
        ),
        document=_pdf("change-request-enrollment-letter.pdf", "enrollment letter"),
        status=ChangeRequestStatus.APPROVED,
        admin_comment="Approved — enrollment letter confirms eligibility.",
        decided_by=admin,
        decided_at=timezone.now(),
    )
    return [pending, decided]


def seed_participants(season: Season, admin: User, *, password: str) -> dict:
    """Create demo universities, teams (every status) and judges (every status).

    Returns a summary dict — see module docstring / callers in ``seed_showcase`` for the
    exact shape (``summary``, ``accounts``, ``institutions``, ``teams``, ``judges``).
    """
    institutions = _seed_institutions()

    teams_by_status: dict[str, list[Team]] = {status: [] for status in TeamStatus.values}
    teams_by_name: dict[str, Team] = {}
    for index, spec in enumerate(TEAM_SPECS, start=1):
        team = _seed_team(spec, index, season, admin, institutions, password)
        teams_by_status[team.status].append(team)
        teams_by_name[team.name] = team
    all_teams = list(teams_by_name.values())

    judges_by_slug: dict[str, JudgeProfile] = {}
    for index, spec in enumerate(JUDGE_SPECS, start=1):
        profile = _seed_judge(spec, index, admin, password)
        judges_by_slug[spec["slug"]] = profile
    all_judges = list(judges_by_slug.values())

    _seed_conflict_declarations(season, judges_by_slug, institutions)
    _seed_change_requests(teams_by_name, admin)

    approved_first = [j for j in all_judges if j.status == JudgeStatus.APPROVED]
    rest = [j for j in all_judges if j.status != JudgeStatus.APPROVED]
    ordered_judges = approved_first + rest

    # Kirish identifikatori — email manzili. Bazadagi qiymat allaqachon
    # normal ko'rinishda (kichik harf), ya'ni foydalanuvchi uni AYNAN shu
    # ko'rinishda teradi — alohida "chiroyli" format kerak emas.
    accounts = {
        "Jamoa vakillari": [
            (team.representative_user.email, f"{team.name} — {team.status}") for team in all_teams
        ],
        "Hakamlar": [
            (profile.user.email, f"{profile.status} — {profile.organization}")
            for profile in ordered_judges
        ],
    }

    return {
        "summary": f"{len(institutions)} OTM, {len(all_teams)} jamoa, {len(all_judges)} hakam",
        "accounts": accounts,
        "institutions": list(institutions.values()),
        "teams": {
            "approved": teams_by_status[TeamStatus.APPROVED],
            "draft": teams_by_status[TeamStatus.DRAFT],
            "submitted": teams_by_status[TeamStatus.SUBMITTED],
            "under_review": teams_by_status[TeamStatus.UNDER_REVIEW],
            "needs_correction": teams_by_status[TeamStatus.NEEDS_CORRECTION],
            "rejected": teams_by_status[TeamStatus.REJECTED],
        },
        "judges": ordered_judges,
    }
