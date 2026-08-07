"""Demo competition cycle for the public showcase: case, memoranda, scores, results.

Populates every competition-stage app for one :class:`~apps.competitions.models.Season`
on top of the people created by :mod:`apps.common.seed.participants`, following the same
order as the end-to-end scenario in ``apps/common/tests/test_tz_e2e.py``: case file →
clarification questions and answers → memoranda → judge assignment and written scores →
oral rounds with venues, timers and speaker scores → appeals and penalties → published
results and awards → certificates.

    from apps.common.seed import competition
    competition.reset(season)
    competition.seed_competition(season, admin, people)

Every status change goes through ``apps.*.services`` so the state machines, audit log
and notifications behave exactly as they would for a real season. The few places that
write a model directly are marked and explained in place; they fall into three groups:
the malware-scan outcome (stub PDFs cannot pass a real metadata check), cosmetic
timestamps (publication dates, timer durations) that make the screens look like a season
that actually ran, and plain data rows with no state machine of their own (venues,
clarifications, awards).

DIQQAT: faqat dev/demo muhiti uchun.

Idempotency note: everything created here hangs off ``season`` (directly or through a
team/memorandum/round), so :func:`reset` simply deletes those rows for that season.
"""

from __future__ import annotations

import contextlib
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from django.core.files.base import ContentFile
from django.db.models import Avg
from django.utils import timezone

from apps.appeals import services as appeal_services
from apps.appeals.models import Appeal, AppealEvidence, AppealStatus, Penalty, PenaltyType
from apps.cases import services as case_services
from apps.cases.models import (
    CaseFile,
    Clarification,
    ClarificationBatch,
    ClarificationQuestion,
    QuestionStatus,
)
from apps.certificates import services as cert_services
from apps.certificates.models import Certificate, CertificateType
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.judges import services as judge_services
from apps.judges.models import JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import AnonymityStatus, Memorandum, ScanStatus, Side
from apps.oral_rounds import services as round_services
from apps.oral_rounds.models import (
    RoundStage,
    SpeakerEvaluation,
    StageType,
    TimerSegment,
    Venue,
)
from apps.results import services as result_services
from apps.results.models import Award, AwardType, ResultStatus, TeamSeasonResult
from apps.teams.models import TeamMember
from apps.written_evaluations import services as wev_services
from apps.written_evaluations.models import AssignmentStatus

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.competitions.models import Season
    from apps.judges.models import JudgeProfile
    from apps.oral_rounds.models import OralRound, TimerSession
    from apps.teams.models import Team

# --------------------------------------------------------------------------------- case

CASE_TITLE = "Cloud Sovereign Ltd v. National Data Protection Authority"
CASE_DESCRIPTION = (
    "A cloud services provider incorporated in State A mirrors the health records of "
    "State B residents in a data centre outside State B. The regulator of State B orders "
    "repatriation of the data and imposes a turnover-based fine; the provider invokes the "
    "bilateral investment treaty and the arbitration clause in its licence. The record "
    "raises questions of digital sovereignty, extraterritorial enforcement, platform "
    "liability and the arbitrability of regulatory sanctions."
)
CASE_VERSIONS = [
    {
        "version": "1.0",
        "is_final": False,
        "published_days_ago": 60,
        "description": CASE_DESCRIPTION,
    },
    {
        "version": "2.0",
        "is_final": True,
        "published_days_ago": 40,
        "description": (
            CASE_DESCRIPTION
            + "\n\nFinal edition: incorporates the corrigenda to paragraphs 14, 27 and 41 "
            "of the record and the annexed licence agreement. This version supersedes v1.0 "
            "and is the only text teams may cite."
        ),
    },
]

# ------------------------------------------------------------------------ clarifications

# team index, question text, status the question should end up in
QUESTION_SPECS = [
    (
        0,
        "Does the licence agreement in Annex 3 contain a valid arbitration clause for "
        "disputes with the regulator, or does it cover only commercial disputes with "
        "private counterparties?",
        QuestionStatus.INCLUDED,
    ),
    (
        1,
        "Are the health records described in paragraph 27 of the record considered "
        "special category personal data under the law of State B, and does that "
        "classification predate the licence?",
        QuestionStatus.INCLUDED,
    ),
    (
        2,
        "May teams rely on decisions of national courts of States that are not parties "
        "to the dispute, or is the record limited to the sources listed in Annex 5?",
        QuestionStatus.UNDER_REVIEW,
    ),
    (
        3,
        "Paragraph 41 mentions a 'temporary suspension of the licence'. Was the "
        "suspension ever lifted, and if so, on what date?",
        QuestionStatus.SUBMITTED,
    ),
    (
        0,
        "Could the Organizing Committee confirm which team will be considered Claimant "
        "in the oral rounds, and share the draw as soon as it is available?",
        QuestionStatus.REJECTED,
    ),
    (
        1,
        "Is the exchange rate used for the turnover-based fine in paragraph 33 the rate "
        "at the date of the decision or at the date of the alleged breach?",
        QuestionStatus.SUBMITTED,
    ),
]

QUESTION_ACCEPT_NOTE = (
    "Accepted — the answer will be published in the next official clarifications batch."
)
QUESTION_REJECT_NOTE = (
    "Rejected — this question concerns the conduct of the competition rather than the "
    "case record. Pairings are published on the Calendar page once the draw is complete."
)

PUBLISHED_CLARIFICATIONS = [
    (
        "Does the licence agreement contain an arbitration clause covering disputes with "
        "the regulator?",
        "Clause 19 of the licence in Annex 3 refers to 'any dispute arising out of or in "
        "connection with this licence'. The Organizing Committee does not interpret the "
        "clause; its scope is a matter to be argued by the parties.",
    ),
    (
        "Are the health records special category personal data under the law of State B?",
        "Yes. Article 4(2) of the Personal Data Act of State B, in force since 2019 and "
        "therefore before the licence was granted, lists health data as a special category.",
    ),
    (
        "May teams cite decisions of international courts and tribunals that are not in "
        "the record?",
        "Yes. Publicly available decisions of international courts and tribunals may be "
        "cited. Facts, however, may be drawn only from the record and from these official "
        "clarifications.",
    ),
    (
        "Is the word limit counted with or without footnotes?",
        "Footnotes are included in the word limit. The cover page, table of contents, "
        "index of authorities and the statement on the use of artificial intelligence are "
        "not counted.",
    ),
]

DRAFT_CLARIFICATIONS = [
    (
        "Was the data centre mentioned in paragraph 12 certified under any international "
        "information security standard?",
        "Draft answer pending confirmation from the Organizing Committee's technical "
        "adviser — do not publish before the drafting group signs off.",
    ),
    (
        "Does the fine in paragraph 33 accrue interest?",
        "Draft answer: the decision is silent on interest. To be confirmed with the "
        "author of the record before publication.",
    ),
]

# ---------------------------------------------------------------------------- memoranda

# Index into the approved-team list; keep them different so both cases are visible.
LATE_TEAM_INDEX = 2  # submits the respondent memorandum after the deadline
REVISED_TEAM_INDEX = 1  # uploads a corrected second version of the claimant memorandum
MEMORANDUM_LATE_MINUTES = 95  # → 1 + 2 × 1 = 3 penalty points (BR-PEN-001)

# ------------------------------------------------------------------- written evaluation

# One sheet per approved team (criteria max: 10 / 5 / 3 / 5 / 7 = 30, step 0.5).
# The respondent sheet and the second judge's sheet are derived from it, so no two
# scores in the season are identical and no ranking ends in a tie. The best written
# score deliberately does NOT belong to the eventual champion (whose lead comes from
# the oral stage), so the awards list is not three lines about the same team.
WRITTEN_SCORES = [
    {
        "legal_analysis_score": "9",
        "facts_score": "4.5",
        "sources_score": "2.5",
        "structure_score": "4.5",
        "formatting_score": "6.5",
    },
    {
        "legal_analysis_score": "8",
        "facts_score": "4",
        "sources_score": "2.5",
        "structure_score": "4",
        "formatting_score": "6",
    },
    {
        "legal_analysis_score": "7",
        "facts_score": "3.5",
        "sources_score": "2",
        "structure_score": "3.5",
        "formatting_score": "5.5",
    },
    {
        "legal_analysis_score": "9.5",
        "facts_score": "4.5",
        "sources_score": "3",
        "structure_score": "4.5",
        "formatting_score": "6.5",
    },
]

WRITTEN_COMMENTS = [
    "Strong treaty analysis and a well-structured argument on jurisdiction. The section "
    "on proportionality of the fine would benefit from more authority; the formatting "
    "follows the rules throughout.",
    "Careful use of the record and a clear line of argument. Several assertions on "
    "extraterritorial enforcement are left without a source, and the index of authorities "
    "is incomplete.",
    "The submission identifies the right issues but stays descriptive; the counter-"
    "arguments of the opposing side are barely addressed. Citation style is inconsistent.",
    "Confident and readable, with a persuasive treatment of the arbitration clause. Minor "
    "deductions for exceeding the recommended length of the statement of facts.",
]

REASSIGN_REASON = (
    "The Organizing Committee ordered an additional independent review of this memorandum "
    "after the anonymity check was queried; the original score is retained in the record."
)
DRAFT_SCORES = {
    "legal_analysis_score": "8",
    "facts_score": "4",
    "structure_score": "4",
}
DRAFT_COMMENT = (
    "Draft — legal analysis, facts and structure scored. Sources and formatting still to "
    "be checked against the index of authorities before submitting."
)

# --------------------------------------------------------------------------- oral rounds

VENUE_SPECS = [
    {
        "name": "Moot Court Hall",
        "room": "Main Building, 2nd floor",
        "type": Venue.VenueType.OFFLINE,
        "meeting_url": "",
        "notes": "Recording equipment and a bailiff desk with the timer console.",
    },
    {
        "name": "Seminar Room 214",
        "room": "Faculty of Law, block B",
        "type": Venue.VenueType.OFFLINE,
        "meeting_url": "",
        "notes": "Reserve hall — projector available, no recording.",
    },
    {
        "name": "Online Chamber A",
        "room": "",
        "type": Venue.VenueType.ONLINE,
        "meeting_url": "https://meet.example.org/idl-moot-chamber-a",
        "notes": "For panels with judges joining from abroad; volunteer runs the timer.",
    },
]

OPERATORS = ["Nigora Sobirova (volunteer)", "Aziz Qodirov (volunteer)"]

# One sheet per approved team (5 criteria × 15 = 75, step 0.5).
ORAL_SCORES = [
    {
        "legal_knowledge_score": "13",
        "answers_score": "13",
        "advocacy_score": "13",
        "rebuttal_score": "12.5",
        "etiquette_score": "13",
    },
    {
        "legal_knowledge_score": "11.5",
        "answers_score": "11",
        "advocacy_score": "12",
        "rebuttal_score": "11",
        "etiquette_score": "12",
    },
    {
        "legal_knowledge_score": "10.5",
        "answers_score": "10",
        "advocacy_score": "11",
        "rebuttal_score": "10",
        "etiquette_score": "11",
    },
    {
        "legal_knowledge_score": "12.5",
        "answers_score": "12",
        "advocacy_score": "12.5",
        "rebuttal_score": "12",
        "etiquette_score": "12.5",
    },
]

# Per-panel-seat nudge, applied to two criteria: three judges never agree exactly,
# and the deltas cancel out so the team's average stays the sheet above.
JUDGE_DELTAS = ["0", "-0.5", "0.5"]

ORAL_COMMENTS = [
    "Composed under questioning and answered directly; the rebuttal was the strongest "
    "part of the pleading.",
    "Well prepared on the facts, less confident on the treaty argument; watch the time "
    "allocation between the two issues.",
    "Courteous and clear, but too much of the submission was read from the script.",
]

SPEAKER_BASE = ["88", "79", "74", "85"]
SPEAKER_NOTES = [
    "Opened on jurisdiction; handled the bench well.",
    "Argued the merits and delivered the rebuttal.",
]
SPEAKERS_PER_ROUND = 2  # only the two advocates who actually pleaded are scored

# Seconds actually used per segment (allocation is 900 / 180 / 900 / 180).
TIMER_USAGE = {
    TimerSegment.CLAIMANT_MAIN: 878,
    TimerSegment.CLAIMANT_REBUTTAL: 164,
    TimerSegment.RESPONDENT_MAIN: 892,
    TimerSegment.RESPONDENT_FINAL: 151,
}

# ------------------------------------------------------------------------------ appeals

PENDING_APPEAL = {
    "description": (
        "During our qualifying round the video connection of the online chamber dropped "
        "twice, for roughly two and four minutes, in the middle of our main submission. "
        "The presiding judge did not stop the clock. The connection log of the platform "
        "is attached."
    ),
    "requested_action": (
        "We ask the Organizing Committee to review the recording and, if the interruption "
        "is confirmed, to disregard the time lost when assessing time management."
    ),
}
PENDING_EVIDENCE_LABEL = "Video platform connection log (export)"

RESOLVED_APPEAL = {
    "description": (
        "During the round our opponents were prompted from the floor: a person seated "
        "behind the respondent's table passed two written notes to the speaker while she "
        "was answering questions from the bench. Rule 8.4 permits notes only between the "
        "team members registered for the round."
    ),
    "requested_action": (
        "We ask the Organizing Committee to establish the facts and to apply the sanction "
        "provided for in Rule 8.4."
    ),
}
RESOLVED_APPEAL_DECISION = (
    "Satisfied. The recording of the round confirms that written notes were passed to the "
    "speaker by a person who is not a registered member of the team. The Organizing "
    "Committee applies a two-point penalty to the final score of the team concerned. The "
    "result of the round itself is not affected, as the panel's assessment was unanimous."
)
RESOLVED_APPEAL_PENALTY_REASON = (
    "Rule 8.4 (outside assistance during a round) — established on the basis of the round "
    "recording following appeal No. 2."
)

# ------------------------------------------------------------------------------- awards

# Award text is stored per language, so the demo data carries all three — the
# public results page is what the customer looks at when checking the Russian
# and English builds.
AWARD_SPECS = {
    AwardType.CHAMPION: {
        "title_uz": "Tanlov g'olibi",
        "title_ru": "Победитель конкурса",
        "title_en": "Competition Champion",
        "description_uz": (
            "Yozma va og'zaki bosqichlar yakunlangach mavsumdagi eng yuqori yakuniy ball."
        ),
        "description_ru": (
            "Наивысший итоговый балл сезона по результатам письменного и устного этапов."
        ),
        "description_en": "Highest final score in the season after the written and oral stages.",
    },
    AwardType.BEST_MEMORANDUM: {
        "title_uz": "Eng yaxshi memorandum",
        "title_ru": "Лучший меморандум",
        "title_en": "Best Memorandum",
        "description_uz": (
            "Da'vogar va javobgar memorandumlari bo'yicha eng yuqori o'rtacha yozma ball."
        ),
        "description_ru": ("Наивысший средний письменный балл по меморандумам истца и ответчика."),
        "description_en": (
            "Highest average written score across the claimant and respondent memoranda."
        ),
    },
    AwardType.BEST_SPEAKER: {
        "title_uz": "Eng yaxshi notiq",
        "title_ru": "Лучший оратор",
        "title_en": "Best Oralist",
        "description_uz": (
            "Saralash raundlari bo'yicha eng yuqori o'rtacha individual notiqlik bali."
        ),
        "description_ru": ("Наивысший средний индивидуальный балл оратора по отборочным раундам."),
        "description_en": (
            "Highest average individual speaker score across the qualifying rounds."
        ),
    },
}


# ------------------------------------------------------------------------------ helpers


def _pdf(name: str) -> ContentFile:
    """Minimal PDF stub — enough for the extension/size validators."""
    return ContentFile(b"%PDF-1.4\n% demo\n", name=name)


def _docx(name: str) -> ContentFile:
    """Minimal DOCX stub (ZIP magic bytes) — enough for the extension validators."""
    return ContentFile(b"PK\x03\x04demo", name=name)


@contextlib.contextmanager
def _deadline_shifted(season: Season, deadline_type: str, ends_at):
    """Move one season deadline for the duration of the block, then put it back.

    Used twice: to keep clarification questions submittable whenever the seeder is run,
    and to make exactly one memorandum arrive late so the penalty column has something
    to show. The original value is always restored.
    """
    deadline = SeasonDeadline.objects.filter(season=season, type=deadline_type).first()
    if deadline is None:
        yield None
        return
    original = deadline.ends_at
    deadline.ends_at = ends_at
    deadline.save(update_fields=["ends_at", "updated_at"])
    try:
        yield deadline
    finally:
        deadline.ends_at = original
        deadline.save(update_fields=["ends_at", "updated_at"])


def _skip_scan(*args, **kwargs) -> None:
    """Stand-in for ``scan_version.delay`` while seeding — see `_background_scan_disabled`."""
    return None


@contextlib.contextmanager
def _background_scan_disabled():
    """Keep ``upload_version`` from queueing the Celery scan for demo uploads.

    The demo files are 30-byte stubs, so the real task would fail the pypdf/python-docx
    metadata check, mark the memorandum FLAGGED and — per TZ §18.3 — leave it out of
    ``assign_judges``. The outcome of a successful scan is written inline instead (see
    :func:`_apply_clean_scan`), which also keeps the seeder independent of whether a
    worker happens to be running.
    """
    from apps.memorandums import tasks

    original = tasks.scan_version.delay
    tasks.scan_version.delay = _skip_scan
    try:
        yield
    finally:
        tasks.scan_version.delay = original


def _apply_clean_scan(memorandum: Memorandum, version) -> None:
    """Write exactly what ``tasks.scan_version`` writes when a scan comes back clean."""
    memorandum.versions.exclude(pk=version.pk).update(is_active=False)
    version.malware_scan_status = ScanStatus.CLEAN
    version.is_active = True
    version.metadata_check_result = {"issues": []}
    version.save(
        update_fields=["malware_scan_status", "is_active", "metadata_check_result", "updated_at"]
    )
    memorandum.active_version = version
    memorandum.anonymity_status = AnonymityStatus.PASSED
    memorandum.save(update_fields=["active_version", "anonymity_status", "updated_at"])


def _shift(scores: dict[str, str], delta: str, fields: tuple[str, ...]) -> dict[str, str]:
    """Copy of ``scores`` with ``delta`` added to ``fields`` (kept on the 0.5 grid)."""
    adjusted = dict(scores)
    for field in fields:
        value = Decimal(adjusted[field]) + Decimal(delta)
        adjusted[field] = str(max(Decimal("0"), value))
    return adjusted


def _written_sheet(index: int, side: str, position: int) -> dict[str, str]:
    """The sheet a given judge fills in for a given team/side (see WRITTEN_SCORES)."""
    sheet = WRITTEN_SCORES[index % len(WRITTEN_SCORES)]
    fields = ("legal_analysis_score", "formatting_score")
    if side == Side.RESPONDENT:
        sheet = _shift(sheet, "-0.5", fields)
    if position:
        sheet = _shift(sheet, "-0.5", fields)
    return sheet


def _oral_sheet(index: int, position: int) -> dict[str, str]:
    sheet = ORAL_SCORES[index % len(ORAL_SCORES)]
    delta = JUDGE_DELTAS[position % len(JUDGE_DELTAS)]
    return _shift(sheet, delta, ("answers_score", "advocacy_score"))


def _speaker_rows(team: Team, index: int, position: int) -> list[dict]:
    """Individual scores for the two advocates who pleaded (FR-OEV-002)."""
    delta = Decimal(JUDGE_DELTAS[position % len(JUDGE_DELTAS)])
    base = Decimal(SPEAKER_BASE[index % len(SPEAKER_BASE)])
    members = team.members.filter(is_active=True)[:SPEAKERS_PER_ROUND]
    return [
        {
            "team_member": member,
            "score": max(Decimal("0"), base - Decimal(3 * seat) + delta),
            "notes": SPEAKER_NOTES[seat % len(SPEAKER_NOTES)],
            "eligible": True,
        }
        for seat, member in enumerate(members)
    ]


def _run_timer(timer: TimerSession, used_seconds: int, operator: str, pause: bool = False) -> None:
    """Play a whole segment through the timer service, with a realistic duration.

    A scripted start/finish would record roughly zero seconds, so the server-side start
    is backdated between the two calls — the elapsed time is computed from it (FR-TIM-003).
    """
    round_services.timer_action(timer, "start", operator=operator)
    timer.started_at = timer.started_at - timedelta(seconds=used_seconds)
    timer.save(update_fields=["started_at", "updated_at"])
    if pause:
        round_services.timer_action(timer, "pause", operator=operator)
        round_services.timer_action(timer, "resume", operator=operator)
    round_services.timer_action(timer, "finish", operator=operator)


def _opponent(oral_round: OralRound, team: Team) -> Team:
    if oral_round.claimant_team_id == team.pk:
        return oral_round.respondent_team
    return oral_round.claimant_team


def _full_name(user: User) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.email


# -------------------------------------------------------------------------------- reset


def reset(season: Season) -> None:
    """Remove this season's demo competition data (case → certificates).

    Ordered so that rows pointing at each other with ``SET_NULL`` (penalties → rounds,
    appeals → rounds, clarifications → questions) go first; the remaining relations are
    cascades from the models listed here.
    """
    Certificate.objects.filter(season=season).delete()
    Award.objects.filter(season=season).delete()
    TeamSeasonResult.objects.filter(season=season).delete()
    Penalty.objects.filter(season=season).delete()
    Appeal.objects.filter(season=season).delete()
    # Cascades: RoundStage → OralRound → RoundJudge, TimerSession, OralEvaluation → speakers
    RoundStage.objects.filter(season=season).delete()
    Venue.objects.filter(season=season).delete()
    # Cascades: Memorandum → MemorandumVersion, WrittenAssignment → WrittenEvaluation
    Memorandum.objects.filter(season=season).delete()
    ClarificationBatch.objects.filter(season=season).delete()
    Clarification.objects.filter(season=season).delete()
    ClarificationQuestion.objects.filter(season=season).delete()
    CaseFile.objects.filter(season=season).delete()


# ---------------------------------------------------------------------------- case file


def _seed_case_files(season: Season, admin: User) -> list[CaseFile]:
    """FR-CLA-001, 005: the published fabula, v1 and the final edition."""
    case_files = []
    for spec in CASE_VERSIONS:
        case_file = CaseFile.objects.create(
            season=season,
            title=CASE_TITLE,
            version=spec["version"],
            description=spec["description"],
            is_final=spec["is_final"],
            file=_pdf(f"idl-moot-case-v{spec['version']}.pdf"),
        )
        case_services.publish_case_file(case_file, actor=admin)
        # Cosmetic: publication happens "now", but the two editions should read as
        # weeks apart on the documents page (CaseFile is ordered by -published_at).
        case_file.published_at = timezone.now() - timedelta(days=spec["published_days_ago"])
        case_file.save(update_fields=["published_at", "updated_at"])
        case_files.append(case_file)
    return case_files


# ------------------------------------------------------------------------ clarifications


def _seed_questions(
    season: Season, teams: list[Team], admin: User
) -> tuple[list[ClarificationQuestion], list[ClarificationQuestion]]:
    """FR-CLA-002, 003: team questions in every status the workflow can reach."""
    submitted = []
    # The seeder may run at any point in the season; questions still need an open window.
    with _deadline_shifted(
        season, DeadlineType.CLARIFICATION_QUESTIONS, timezone.now() + timedelta(days=1)
    ):
        for team_index, text, target in QUESTION_SPECS:
            question = case_services.submit_question(teams[team_index % len(teams)], text)
            submitted.append((question, target))

    questions, accepted = [], []
    for question, target in submitted:
        questions.append(question)
        if target == QuestionStatus.SUBMITTED:
            continue
        case_services.set_question_status(question, QuestionStatus.UNDER_REVIEW, actor=admin)
        if target == QuestionStatus.UNDER_REVIEW:
            continue
        if target == QuestionStatus.REJECTED:
            case_services.set_question_status(
                question, QuestionStatus.REJECTED, actor=admin, note=QUESTION_REJECT_NOTE
            )
            continue
        case_services.set_question_status(
            question, QuestionStatus.ACCEPTED, actor=admin, note=QUESTION_ACCEPT_NOTE
        )
        accepted.append(question)
    return questions, accepted


def _seed_clarification_batches(
    season: Season, accepted: list[ClarificationQuestion], admin: User
) -> list[ClarificationBatch]:
    """FR-CLA-004: one published batch (which flips its questions to INCLUDED) and a draft."""
    published = ClarificationBatch.objects.create(
        season=season,
        title="Official Clarifications No. 1",
        file=_pdf("official-clarifications-1.pdf"),
    )
    for order, (public_question, answer) in enumerate(PUBLISHED_CLARIFICATIONS, start=1):
        Clarification.objects.create(
            season=season,
            batch=published,
            question=accepted[order - 1] if order <= len(accepted) else None,
            public_question=public_question,
            answer=answer,
            display_order=order,
        )
    case_services.publish_batch(published, actor=admin)

    draft = ClarificationBatch.objects.create(
        season=season, title="Official Clarifications No. 2 (in preparation)"
    )
    for order, (public_question, answer) in enumerate(DRAFT_CLARIFICATIONS, start=1):
        Clarification.objects.create(
            season=season,
            batch=draft,
            public_question=public_question,
            answer=answer,
            display_order=order,
        )
    return [published, draft]


# ----------------------------------------------------------------------------- memoranda


def _upload(memorandum: Memorandum, version_number: int, actor: User):
    """FR-MEM-002..005: one submission, named after the team's anonymous code."""
    code = memorandum.team.anonymous_code
    version = memo_services.upload_version(
        memorandum,
        _pdf(f"{code}-{memorandum.side}-v{version_number}.pdf"),
        _docx(f"{code}-{memorandum.side}-v{version_number}.docx"),
        actor=actor,
    )
    _apply_clean_scan(memorandum, version)
    return version


def _seed_memoranda(season: Season, teams: list[Team]) -> dict:
    """Claimant and respondent memoranda for every approved team (FR-MEM-001)."""
    memoranda, versions = [], 0
    with _background_scan_disabled():
        for index, team in enumerate(teams):
            actor = team.representative_user
            for side in (Side.CLAIMANT, Side.RESPONDENT):
                memorandum = memo_services.get_or_create_memorandum(team, side)
                if index == LATE_TEAM_INDEX and side == Side.RESPONDENT:
                    # One late submission so the penalty column is not empty. The
                    # deadline moves back for this single upload only, and the service
                    # computes late_minutes and the penalty exactly as in production.
                    late_at = timezone.now() - timedelta(minutes=MEMORANDUM_LATE_MINUTES)
                    with _deadline_shifted(season, DeadlineType.RESPONDENT_MEMORANDUM, late_at):
                        _upload(memorandum, 1, actor)
                else:
                    _upload(memorandum, 1, actor)
                versions += 1
                if index == REVISED_TEAM_INDEX and side == Side.CLAIMANT:
                    # FR-MEM-003: a corrected re-upload — both versions are kept,
                    # only the newest one is active.
                    _upload(memorandum, 2, actor)
                    versions += 1
                memoranda.append(memorandum)
    return {"memoranda": memoranda, "versions": versions}


# -------------------------------------------------------------------- written evaluation


def _seed_reassignment_draft(team: Team, judges: list[JudgeProfile], admin: User):
    """FR-ASG-003 + FR-WEV-003: a re-review that is still open as a draft.

    Reassigning a completed assignment keeps the two submitted scores the memorandum
    needs (FR-WEV-005) while leaving one evaluation form open in a judge's cabinet, so
    both the read-only and the editable evaluation screens have data behind them.
    """
    memorandum = Memorandum.objects.filter(team=team, side=Side.CLAIMANT).first()
    if memorandum is None:
        return None
    assignment = memorandum.assignments.filter(status=AssignmentStatus.COMPLETED).first()
    taken = set(memorandum.assignments.values_list("judge_id", flat=True))
    replacement = next(
        (
            judge
            for judge in judges
            if judge.pk not in taken
            and not judge_services.has_conflict_with_team(judge, memorandum.team)
        ),
        None,
    )
    if assignment is None or replacement is None:
        return None
    reassigned = wev_services.reassign(assignment, replacement, actor=admin, reason=REASSIGN_REASON)
    return wev_services.save_evaluation(
        reassigned, DRAFT_SCORES, DRAFT_COMMENT, actor=replacement.user, submit=False
    )


def _seed_written_evaluations(
    season: Season, teams: list[Team], judges: list[JudgeProfile], admin: User
) -> dict:
    """FR-ASG-002 + FR-WEV-003, 004: automatic assignment, then two scores per memorandum."""
    for judge in judges:
        # FR-JUD-003: the default cap (4) is just under what 8 memoranda × 2 judges
        # needs once conflicts are excluded, which would leave a memorandum unassigned.
        judge_services.set_workload(judge, actor=admin, max_written=6, max_oral=6)

    report = wev_services.assign_judges(season, actor=admin)
    team_index = {team.pk: index for index, team in enumerate(teams)}

    submitted = 0
    memoranda = Memorandum.objects.filter(season=season).select_related("team")
    for memorandum in memoranda:
        index = team_index.get(memorandum.team_id, 0)
        assignments = memorandum.assignments.select_related("judge__user").order_by("created_at")
        for position, assignment in enumerate(assignments):
            wev_services.save_evaluation(
                assignment,
                _written_sheet(index, memorandum.side, position),
                WRITTEN_COMMENTS[(index + position) % len(WRITTEN_COMMENTS)],
                actor=assignment.judge.user,
                submit=True,
            )
            submitted += 1

    draft = _seed_reassignment_draft(teams[0], judges, admin)
    return {
        "assigned": report["assigned"],
        "skipped": report["skipped"],
        "submitted": submitted,
        "drafts": 1 if draft else 0,
    }


# --------------------------------------------------------------------------- oral rounds


def _seed_venues(season: Season) -> list[Venue]:
    return [Venue.objects.create(season=season, **spec) for spec in VENUE_SPECS]


def _seed_oral_rounds(season: Season, teams: list[Team], admin: User) -> dict:
    """FR-RND, FR-TIM, FR-OEV: a full qualifying stage, played out and finalized."""
    venues = _seed_venues(season)
    stage = RoundStage.objects.create(
        season=season,
        name="Qualifying Rounds",
        order=1,
        type=StageType.QUALIFYING,
        judge_count=3,
        advances_count=2,
    )
    pairing = round_services.generate_qualifying_pairings(stage, actor=admin)
    team_index = {team.pk: index for index, team in enumerate(teams)}
    first_start = timezone.now() - timedelta(days=2)

    evaluations = 0
    rounds_by_team: dict = {}
    for offset, oral_round in enumerate(stage.rounds.order_by("round_number")):
        oral_round.venue = venues[offset % len(venues)]
        oral_round.starts_at = first_start + timedelta(hours=2 * offset)
        oral_round.operator_name = OPERATORS[offset % len(OPERATORS)]
        oral_round.save(update_fields=["venue", "starts_at", "operator_name", "updated_at"])
        rounds_by_team[oral_round.claimant_team_id] = oral_round
        rounds_by_team[oral_round.respondent_team_id] = oral_round

        round_services.assign_round_judges(oral_round, actor=admin)
        # §6.6: a long-lived operator link so the timer console is reachable in the demo.
        round_services.issue_operator_token(oral_round, actor=admin, hours=24 * 7)
        for position, timer in enumerate(round_services.create_timers(oral_round)):
            _run_timer(
                timer,
                TIMER_USAGE[timer.segment],
                oral_round.operator_name,
                pause=offset == 0 and position == 0,
            )

        panel = oral_round.judges.select_related("judge__user").order_by("created_at")
        for position, round_judge in enumerate(panel):
            for team in (oral_round.claimant_team, oral_round.respondent_team):
                index = team_index.get(team.pk, 0)
                round_services.submit_oral_evaluation(
                    oral_round,
                    round_judge.judge,
                    team,
                    _oral_sheet(index, position),
                    ORAL_COMMENTS[(index + position) % len(ORAL_COMMENTS)],
                    actor=round_judge.judge.user,
                    speaker_scores=_speaker_rows(team, index, position),
                )
                evaluations += 1
        round_services.finalize_round(oral_round, actor=admin)

    return {
        "stage": stage,
        "venues": venues,
        "rounds": pairing["created"],
        "evaluations": evaluations,
        "rounds_by_team": rounds_by_team,
    }


# ------------------------------------------------------------------------------ appeals


def _seed_appeals(teams: list[Team], rounds_by_team: dict, admin: User) -> list[Appeal]:
    """FR-APL-001..004: one appeal still under review, one satisfied with a penalty."""
    pending_team = teams[2 % len(teams)]
    pending = appeal_services.submit_appeal(
        pending_team,
        PENDING_APPEAL["description"],
        requested_action=PENDING_APPEAL["requested_action"],
        related_round=rounds_by_team.get(pending_team.pk),
    )
    AppealEvidence.objects.create(
        appeal=pending,
        file=_pdf("appeal-1-connection-log.pdf"),
        description=PENDING_EVIDENCE_LABEL,
    )
    appeal_services.set_appeal_status(pending, AppealStatus.UNDER_REVIEW, actor=admin)

    claiming_team = teams[1 % len(teams)]
    oral_round = rounds_by_team.get(claiming_team.pk)
    accused = _opponent(oral_round, claiming_team) if oral_round else None
    resolved = appeal_services.submit_appeal(
        claiming_team,
        RESOLVED_APPEAL["description"],
        requested_action=RESOLVED_APPEAL["requested_action"],
        related_team=accused,
        related_round=oral_round,
    )
    appeal_services.set_appeal_status(resolved, AppealStatus.UNDER_REVIEW, actor=admin)
    appeal_services.set_appeal_status(
        resolved, AppealStatus.SATISFIED, actor=admin, decision=RESOLVED_APPEAL_DECISION
    )
    if accused is not None:
        appeal_services.apply_penalty(
            team=accused,
            points=Decimal("2"),
            reason=RESOLVED_APPEAL_PENALTY_REASON,
            actor=admin,
            penalty_type=PenaltyType.RULE_VIOLATION,
            oral_round=oral_round,
            appeal=resolved,
        )
    return [pending, resolved]


# ------------------------------------------------------------------------------ results


def _seed_awards(season: Season, ranked: list[TeamSeasonResult], admin: User) -> list[Award]:
    """FR-RES-007: the three standard nominations, published with the results."""
    awards = []

    def _create(award_type, **fields) -> None:
        awards.append(
            Award.objects.create(
                season=season,
                type=award_type,
                **AWARD_SPECS[award_type],
                approved_by=admin,
                is_published=True,
                **fields,
            )
        )

    if ranked:
        _create(AwardType.CHAMPION, team=ranked[0].team)

    scored = [result for result in ranked if result.written_raw is not None]
    if scored:
        best_written = max(scored, key=lambda result: result.written_raw)
        _create(AwardType.BEST_MEMORANDUM, team=best_written.team)

    top_speaker = (
        SpeakerEvaluation.objects.filter(
            eligible_for_best_speaker=True,
            oral_evaluation__oral_round__stage__season=season,
        )
        .values("team_member_id")
        .annotate(average=Avg("score"))
        .order_by("-average")
        .first()
    )
    if top_speaker:
        member = TeamMember.objects.filter(pk=top_speaker["team_member_id"]).first()
        if member is not None:
            _create(AwardType.BEST_SPEAKER, team=member.team, team_member=member)
    return awards


def _seed_results(season: Season, admin: User) -> tuple[list[TeamSeasonResult], list[Award]]:
    """FR-RES-004..007: calculate, walk the workflow to published, then award."""
    ranked = result_services.calculate_season_results(season, actor=admin)
    for status in (ResultStatus.UNDER_REVIEW, ResultStatus.APPROVED, ResultStatus.PUBLISHED):
        result_services.set_results_status(season, status, actor=admin)
    return ranked, _seed_awards(season, ranked, admin)


# ------------------------------------------------------------------------- certificates


def _seed_certificates(
    season: Season,
    teams: list[Team],
    judges: list[JudgeProfile],
    ranked: list[TeamSeasonResult],
    awards: list[Award],
    admin: User,
) -> list[Certificate]:
    """FR-CER-002: certificates in four recipient categories (rendered by WeasyPrint)."""
    certificates = []
    champion = ranked[0].team if ranked else teams[0]
    certificates.append(
        cert_services.generate_certificate(
            season=season,
            recipient_type=CertificateType.WINNER,
            recipient_name=champion.name,
            recipient_email=champion.representative_user.email,
            team_or_institution=champion.institution.name if champion.institution else "",
            award_title=AWARD_SPECS[AwardType.CHAMPION]["title_uz"],
            role_label="Winning team",
            actor=admin,
        )
    )

    best_speaker = next((award for award in awards if award.type == AwardType.BEST_SPEAKER), None)
    if best_speaker and best_speaker.team_member:
        member = best_speaker.team_member
        certificates.append(
            cert_services.generate_certificate(
                season=season,
                recipient_type=CertificateType.WINNER,
                recipient_name=f"{member.first_name} {member.last_name}",
                recipient_email=member.email,
                recipient_reference=str(member.pk),
                team_or_institution=member.team.name,
                award_title=AWARD_SPECS[AwardType.BEST_SPEAKER]["title_uz"],
                role_label="Oralist",
                actor=admin,
            )
        )

    for team in teams[1:3]:
        member = team.members.filter(is_active=True).first()
        if member is None:
            continue
        certificates.append(
            cert_services.generate_certificate(
                season=season,
                recipient_type=CertificateType.PARTICIPANT,
                recipient_name=f"{member.first_name} {member.last_name}",
                recipient_email=member.email,
                recipient_reference=str(member.pk),
                team_or_institution=team.name,
                role_label="Participant",
                actor=admin,
            )
        )

    for judge in judges[:2]:
        certificates.append(
            cert_services.generate_certificate(
                season=season,
                recipient_type=CertificateType.JUDGE,
                recipient_name=_full_name(judge.user),
                recipient_email=judge.user.email,
                recipient_reference=str(judge.pk),
                team_or_institution=judge.organization,
                role_label="Member of the panel of judges",
                actor=admin,
            )
        )
    return certificates


# --------------------------------------------------------------------------- entry point


def seed_competition(season: Season, admin: User, people: dict) -> dict:
    """Run one full competition cycle for ``season`` over already-seeded participants.

    ``people`` is what :func:`apps.common.seed.participants.seed_participants` returns;
    only its approved teams and approved judges take part, exactly as in a real season.
    Returns a summary dict — see the callers in ``seed_showcase``.
    """
    teams = list(people["teams"]["approved"])
    judges = [judge for judge in people["judges"] if judge.status == JudgeStatus.APPROVED]
    if len(teams) < 2 or len(judges) < 2:
        return {"summary": "musobaqa ma'lumoti yaratilmadi — tasdiqlangan jamoa/hakam yetarli emas"}

    case_files = _seed_case_files(season, admin)
    questions, accepted = _seed_questions(season, teams, admin)
    batches = _seed_clarification_batches(season, accepted, admin)
    memoranda = _seed_memoranda(season, teams)
    written = _seed_written_evaluations(season, teams, judges, admin)
    oral = _seed_oral_rounds(season, teams, admin)
    appeals = _seed_appeals(teams, oral["rounds_by_team"], admin)
    ranked, awards = _seed_results(season, admin)
    certificates = _seed_certificates(season, teams, judges, ranked, awards, admin)

    summary = (
        f"{len(case_files)} Fabula versiyasi, {len(questions)} savol, "
        f"{len(batches)} izoh to'plami, {len(memoranda['memoranda'])} memorandum "
        f"({memoranda['versions']} versiya), {written['submitted']} yozma baho "
        f"(+{written['drafts']} qoralama), {oral['rounds']} og'zaki raund "
        f"({len(oral['venues'])} zal, {oral['evaluations']} baho), "
        f"{len(appeals)} e'tiroz, {len(ranked)} natija, {len(awards)} mukofot, "
        f"{len(certificates)} sertifikat"
    )
    return {
        "summary": summary,
        "case_files": case_files,
        "questions": questions,
        "batches": batches,
        "memoranda": memoranda["memoranda"],
        "written": written,
        "oral": oral,
        "appeals": appeals,
        "results": ranked,
        "awards": awards,
        "certificates": certificates,
    }
