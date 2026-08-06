# Administrator guide

This walks an organizing-committee administrator through one full season, in the order things
actually happen, using the real routes under `/management/...`. Every action described here is
also written to the audit log (`/management/audit/`) when it changes state. All `/management/...`
routes require `role=admin` or `role=superadmin` (or Django superuser).

See also: `docs/business-formulas.md` for the exact math behind penalties/scores/ranking, and
`docs/url-map.md` for the full route table.

## 1. Create a season, deadlines, and scoring config

- **`/management/seasons/create/`** — create the `Season` (name, year, slug, timezone — defaults to
  `Asia/Tashkent`, language). Creating a season also creates its `SeasonScoringConfig` with the
  standard defaults in the same transaction (`create_season_with_defaults`): written weight 30 /
  oral weight 70, written max 30, oral max 75, 0.5-point scoring steps, the default tie-break chain,
  and the default late-penalty formula (1 point for the first hour, 2 points per started hour after
  that, 24-hour hard cutoff).
- **`/management/seasons/<pk>/`** — season detail; **`/management/seasons/<pk>/edit/`** to change
  name/dates/status/`settings` (JSON — e.g. `max_teams_per_university`, `max_memorandum_mb`,
  `oral_timer_seconds`).
- **`/management/seasons/<season_pk>/deadlines/add/`** and
  **`/management/seasons/deadlines/<pk>/edit/`** — one `SeasonDeadline` per `DeadlineType`
  (team registration, judge registration, case release, clarification questions, clarifications
  release, Claimant memorandum, Respondent memorandum, written evaluation, oral rounds, appeals,
  results publication). Each is `season + type` unique — set them all before opening registration.
- Mark exactly one season as **current** (`is_current=True`) — the home page and most participant
  views default to the current season; `Season.save()` automatically clears the flag on every other
  season, so there is never more than one current season.
- Move the season through its status machine (`draft → registration_open → registration_closed →
  written_stage → oral_stage → results_pending → published → archived`) from the edit form as the
  competition progresses — most write actions elsewhere check `ensure_not_archived(season)` and will
  refuse once a season is `archived`.

## 2. Review teams and judges

- **`/management/teams/`** — searchable/filterable list of all applications. Open a team
  (**`/management/teams/<pk>/`**) to see its full profile, members, coach, and documents.
- Workflow buttons on the detail page follow `apps.teams.services`' state machine: **Start Review**
  (`Submitted → Under Review`) → **Approve** (`Under Review → Approved`, auto-assigns the
  `IDL-YYYY-XNNNN` anonymous code) / **Return for Correction** (`→ Needs Correction`, requires a
  comment, team can resubmit) / **Reject** (`→ Rejected`, requires a reason). Approved teams can
  later be **Disqualified** or **Withdrawn**.
  - **Override code** (`/management/teams/<pk>/code/`) lets an admin manually change a team's
    anonymous code — always requires a reason, always audited (`override_anonymous_code`).
  - **Change requests** — post-approval composition changes a team submits at `/team/change-
    requests/new/` are decided at `/management/teams/change-requests/<pk>/decide/`.
- **`/management/institutions/`** — the deduplicated institution directory; **`/management/
  institutions/merge/`** re-points one institution's teams onto another and deletes the duplicate
  (`merge_institutions`) — use this for near-duplicate free-text entries that normalization alone
  didn't catch (whitespace/case variants are already normalized automatically; genuine misspellings
  need this manual merge).
- **`/management/judges/`** — same review pattern: **Start Review** → **Approve** / **Reject**;
  approved judges can later be **Suspended** / **Reinstated**.
  - **`/management/judges/<pk>/workload/`** — set `max_written_assignments` and `max_oral_rounds`
    per judge; these caps are enforced by both auto-assignment algorithms (§6, §9 below).
  - **`/management/judges/documents/<pk>/decide/`** — verify/reject an individual uploaded document
    (CV, diploma, certificate).
  - **`/management/judges/conflicts/`** — overview of all declared conflicts of interest
    (season-wide / specific team / specific institution), used to sanity-check before assignment.

## 3. Publish the case (fabula)

- **`/management/cases/add/`** and **`/management/cases/<pk>/edit/`** — create/update `CaseFile`
  versions. **`/management/cases/<pk>/publish/`** (`publish_case_file`) marks it published and
  emails every approved team at once; the public page is `/case/`. Mark the last version `is_final`
  once the fabula is locked (FR-CLA-005).

## 4. Clarifications batches

- **`/management/cases/questions/`** — moderation queue for team-submitted questions
  (`ClarificationQuestion`, only visible to the submitting team until answered — FR-CLA-003).
  **`/management/cases/questions/<pk>/status/`** moves a question through `Submitted → Under Review
  → Accepted/Rejected → Included`.
- **`/management/cases/batches/add/`** — compose an official-answer batch; add individual
  clarifications with **`/management/cases/batches/<pk>/clarifications/add/`** (optionally linking
  an accepted question, which then flips to `Included`). **`/management/cases/batches/<pk>/
  publish/`** (`publish_batch`) publishes the whole batch atomically and emails every approved team
  **at the same time** (FR-CLA-004 — never a rolling release). Public page: `/clarifications/`.

## 5. Monitor memoranda

- **`/management/memorandums/`** — one row per `Memorandum` (season × team × side), with submission
  status, late minutes, penalty, and antivirus/anonymity-check status. Open a row
  (**`/management/memorandums/<pk>/`**) for detail, including version history and the
  `metadata_check_result` from the PDF/DOCX metadata scan (`apps.memorandums.tasks.scan_version`).
- **Penalty override** (`/management/memorandums/<pk>/penalty/`) — manually set
  `penalty_points`, overriding the BR-PEN auto-calculation; a reason is mandatory
  (`override_penalty`). Once overridden, future re-uploads on that memorandum no longer
  auto-recompute the penalty.
- **Late exception** (`/management/memorandums/<pk>/exception/`) — grants an admin exception past
  the 24-hour hard cutoff (`grant_late_exception`), lifting a `Written Stage Disqualified` status if
  one was already applied; requires a reason.
- **Deadline extension for everyone** (`/management/memorandums/deadline-extension/`) — for a
  confirmed outage/technical failure, extends a `SeasonDeadline`'s `ends_at` for **all** teams at
  once (`extend_deadline_for_all`, FR-MEM-009), with a mandatory reason and a notification to every
  approved team.
- **Anonymity status** (`/management/memorandums/<pk>/anonymity/`) — override
  `AnonymityStatus` (`pending`/`passed`/`flagged`) if a judge raised an anonymity-violation flag
  during evaluation (§6) or a manual review disagrees with the automated metadata check. This gate
  matters beyond monitoring: **only memoranda whose anonymity status is `passed` are eligible for
  automatic judge assignment** (§6) — anything still `pending` or `flagged` is skipped until an
  admin clears it here.

## 6. Assign judges (written)

- **`/management/written-evaluations/assign/`** (`assign_judges`) — runs the automatic-assignment
  algorithm across every `SUBMITTED` memorandum that has passed its anonymity check
  (`anonymity_status=passed`) and has no assigned/incomplete judge pair: picks the two least-loaded
  eligible approved judges per memorandum (random tiebreak), skipping any judge with a declared
  conflict against that team/institution or already at their `max_written_assignments` cap.
  Memoranda still `pending`/`flagged` on anonymity are reported back as skipped with a "review
  before assigning" note (resolve via §5's Anonymity status action); memoranda that can't get a
  full pair for other reasons (not enough eligible judges) are also listed as skipped — resolve by
  raising a judge's cap, approving more judges, or reassigning manually.
- **`/management/written-evaluations/`** — assignment list/monitor (who has/hasn't submitted).
  **`/management/written-evaluations/scores/`** — scores overview across all assignments.
- **`/management/written-evaluations/assignments/<pk>/reassign/`** — manually move an assignment to
  a different judge (`reassign`, requires a reason); the old assignment is kept with status
  `Reassigned` for history, a new one is created.
- **`/management/written-evaluations/evaluations/<pk>/reopen/`** — reopen a **submitted**
  evaluation for correction (`reopen_evaluation`, admin-only, reason required) — a judge can never
  edit their own submitted score (CLAUDE.md invariant 5).

## 7. Stages, pairings, round judges, timers, operator links

- **`/management/rounds/`** — list/create `RoundStage`s (Qualifying / Quarterfinal / Semifinal /
  Final / Other), each with an `order` and a `judge_count` (must be odd — FR-RND-006).
- **`/management/rounds/stages/<pk>/generate/random/`** — random qualifying pairings
  (`generate_qualifying_pairings`): shuffles teams, avoids pairing two teams from the same
  institution and repeat matchups where a valid alternative exists, and balances Claimant/
  Respondent role counts.
- **`/management/rounds/stages/<pk>/generate/seed/`** — seeded knockout pairings
  (`generate_seeded_pairings`, 1st seed vs. last seed, etc.) — pass in the ranked team order (e.g.
  from qualifying results).
- **`/management/rounds/rounds/<pk>/schedule/`** — set date/time and venue for a round (visible to
  teams at `/team/schedule/` and judges at `/judge/rounds/`).
- **`/management/rounds/rounds/<pk>/assign-judges/`** (`assign_round_judges`) — assigns the stage's
  configured odd number of least-loaded eligible judges to the round, one marked presiding; also
  reachable per-round via **`/management/rounds/venues/`** for venue CRUD.
- **`/management/rounds/rounds/<pk>/timers/create/`** — creates the four standard `TimerSession`
  segments (Claimant main 15 min, Claimant rebuttal 3 min, Respondent main 15 min, Respondent final
  reply 3 min — overridable per season via `settings["oral_timer_seconds"]`).
- **`/management/rounds/rounds/<pk>/operator-link/`** — issues a time-limited (default 8h) signed
  timer-operator link (`issue_operator_token`). **The raw token is shown only once** — copy it
  immediately and send it to whoever is running the physical/virtual timer for that round; it is
  stored only as a hash server-side and cannot be retrieved again (a new link can always be reissued,
  invalidating the old one).

## 8. Finalize rounds

- **`/management/rounds/rounds/<pk>/finalize/`** (`finalize_round`) — only allowed once every
  assigned judge has submitted an evaluation for **both** teams in the round. The system suggests a
  winner (higher average total score); if the two teams are exactly tied, the admin must pick the
  winner explicitly. Finalizing sets `winner_team`, timestamps it, and is what feeds
  `team_wins()`/the oral component into the season ranking (§10).

## 9. Appeals

- **`/management/appeals/`** / **`/management/appeals/<pk>/`** — review team-submitted appeals
  (never appeals *against a judge's score itself* — the team-facing form warns about this,
  FR-APL-002). **`/management/appeals/<pk>/status/`** moves an appeal through `Submitted → Under
  Review → (Info Requested ↔ Under Review) → Satisfied/Rejected → Closed`; `Satisfied`/`Rejected`
  require decision text and notify the team.
- **`/management/appeals/<pk>/penalty/`** — attach a `Penalty` (`apply_penalty`) as the outcome of
  an appeal or any other rule violation — positive points, mandatory reason, feeds into the final
  ranking as an *extra* penalty (separate from the late-submission penalty already netted out of the
  written score — see `docs/business-formulas.md` §4). **`/management/appeals/penalties/<pk>/
  deactivate/`** reverses a penalty without deleting its record.

## 10. Calculate, review, approve, publish results

- **`/management/results/`** — results dashboard for the selected season.
- **`/management/results/calculate/`** (`calculate_season_results`) — computes every approved,
  non-written-disqualified team's written/oral components, applies active penalties, ranks by final
  score, and resolves ties using the season's configured chain (oral → written → wins by default;
  anything still tied is flagged `admin_decision_required` for manual resolution — see
  `docs/business-formulas.md` §5). Safe to re-run — it's an `update_or_create` per team.
- **`/management/results/advance/`** (`set_results_status`) — strictly sequential workflow
  `Calculated → Under Review → Approved → Published`; only `Published` results appear on the public
  `/results/` page, and publishing notifies every team of its rank.
- **`/management/results/awards/add/`** (and `/edit/` / `/delete/`) — nominations: Competition
  Champion, Best Memorandum, Best Oralist, or a custom award (FR-RES-007).

## 11. Certificates

- **`/management/certificates/`** — list/filter issued certificates by recipient type
  (Participant/Coach/Judge/Expert/Organizer/Winner).
- **`/management/certificates/generate/`** — issue one certificate at a time (name, recipient type,
  optional award title/team/institution label) — produces a WeasyPrint PDF with an embedded QR code
  linking to `/certificates/verify/?code=...` and a serial number `IDL-<year>-C<00001>`.
- **`/management/certificates/bulk-generate/`** — queues a background Celery task
  (`bulk_generate_certificates.delay`) to generate certificates for a whole season at once; it does
  not block the request, so refresh the certificate list after a moment to see them appear.
- **`/management/certificates/<pk>/revoke/`** (`revoke_certificate`) — marks a certificate revoked
  with a mandatory reason; a revoked certificate still exists (audit trail, `Certificate.is_valid`
  becomes `False`) and `/certificates/download/<code>/` starts returning `404` for it, while
  `/certificates/verify/` can still look it up so a verifier sees its revoked status rather than a
  dead link.
- **`/management/certificates/templates/`** — manage `CertificateTemplate` HTML (with a live
  **`/management/certificates/templates/preview/`**); if none exists, generation falls back to the
  built-in default template.
- **Delivery is manual, not automatic**: generating a certificate (single or bulk) does not send any
  email to the recipient — `generate_certificate`/`bulk_generate_certificates` only create the
  `Certificate` row and PDF. The certificate list page links each row to
  `/certificates/download/<verification_code>/`; an administrator downloads it from there and
  distributes it (email attachment, printout, ceremony, etc.). Keep this in mind when planning the
  certificate-issuance step at the end of a season — it needs a manual follow-up, not just a click.

## 12. Reports and statistics

- **`/management/reports/`** — pick a season, then download any of: **Teams**, **Team members**,
  **Judges** (season-independent), **Memoranda**, **Written scores**, **Oral rounds**, **Appeals**,
  **Ranking**, **Certificates** — each a `.xlsx` workbook (`openpyxl`) named
  `<report-slug>-<season-slug>.xlsx`.
- **`/management/reports/statistics/`** — read-only cross-season table (teams, countries,
  institutions, submitted memoranda, approved judges who actually served, finalized rounds,
  certificates issued) — this is the "mavsumlararo statistika" view (TZ §19/§23).

## 13. Archive the season

- **`/management/seasons/<pk>/archive/`** (`archive_season`) — sets the season to `archived` and
  clears `is_current`. Nothing is deleted; the season becomes **read-only**: every write-path
  service that touches season data checks `ensure_not_archived()` first (team submission,
  memorandum upload, clarification questions/batches, appeals — see the source list in
  `apps/competitions/services.py`'s callers) and will raise a validation error if attempted against
  an archived season. Do this only once results are published and no further corrections are
  expected — it's the intended long-term state for a finished season, kept for historical/statistics
  purposes rather than deleted (TZ §19).

## Other admin-only utilities

- **`/management/emails/`** — every outgoing email as an `EmailLog` row (subject, recipient,
  status, attempts, error); **`/management/emails/<pk>/retry/`** re-queues a failed send.
- **`/management/audit/`** — read-only `AuditLog` viewer (actor, action, before/after JSON, reason,
  IP/user-agent, timestamp) — this is the record of every action described above; it cannot be
  edited or deleted (append-only, FR-AUD-003).
