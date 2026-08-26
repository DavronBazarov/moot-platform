# Administrator guide

This walks an organizing-committee administrator through one full season, in the order things
actually happen, using the real routes under `/management/...`. Every action described here is
also written to the audit log (`/management/audit/`) when it changes state. All `/management/...`
routes require `role=admin` or `role=superadmin` (or Django superuser).

See also: `docs/business-formulas.md` for the exact math behind penalties/scores/ranking,
`docs/url-map.md` for the full route table, and `docs/tz-chetlashish.md` for the deviations from the
technical specification that shape this guide.

> **Users log in with their email address.** Every message described below is delivered two ways at
> once: as an in-cabinet notification (`/notifications/`) and by email — both come from the same
> `notify_user()` call, so you never have to trigger one separately from the other. Outgoing mail is
> logged (never its text, only template and metadata) at **`/management/emails/`**, where you can
> retry a failed send. Registration also sends a confirmation link (an unconfirmed account can sign
> in and browse but not submit an application), and a forgotten password is normally the user's own
> job at `/accounts/password/reset/` — you only step in when their mailbox is unreachable, see
> [Users and password reset](#users-and-password-reset).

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
  notifies every approved team at once; the public page is `/case/`. Mark the last version `is_final`
  once the fabula is locked (FR-CLA-005).

## 4. Clarifications batches

- **`/management/cases/questions/`** — moderation queue for team-submitted questions
  (`ClarificationQuestion`, only visible to the submitting team until answered — FR-CLA-003).
  **`/management/cases/questions/<pk>/status/`** moves a question through `Submitted → Under Review
  → Accepted/Rejected → Included`.
- **`/management/cases/batches/add/`** — compose an official-answer batch; add individual
  clarifications with **`/management/cases/batches/<pk>/clarifications/add/`** (optionally linking
  an accepted question, which then flips to `Included`). **`/management/cases/batches/<pk>/
  publish/`** (`publish_batch`) publishes the whole batch atomically and notifies every approved
  team **at the same time** (FR-CLA-004 — never a rolling release). Public page: `/clarifications/`.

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
- **Delivery is manual, not automatic**: generating a certificate (single or bulk) notifies nobody —
  `generate_certificate`/`bulk_generate_certificates` only create the `Certificate` row and PDF.
  (TZ FR-NOT-001 does list "certificate is ready"; that notification is a known open gap, recorded in
  `docs/tz-chetlashish.md` §5.2.) The certificate list page links each row to
  `/certificates/download/<verification_code>/`; an administrator downloads it from there and
  distributes it (printout, ceremony, direct handover, etc.). Keep this in mind when planning the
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

## Users and password reset

**Self-service comes first.** A user who forgets their password normally recovers it themselves at
`/accounts/password/reset/` — a reset link is emailed to them. The administrator route below is the
fallback for when that cannot work: a dead mailbox, a full inbox, or an address typed wrong at
sign-up. It stays for exactly that reason (TZ FR-AUTH-003 is otherwise implemented as written — see
`docs/tz-chetlashish.md`).

- **`/management/users/`** — every account: role, email, name, active/blocked status; filter by role
  and by active/blocked. The search box is a plain substring match against email, first name or last
  name.
- **`/management/users/<uuid:pk>/`** — the account card, including whether the email address is
  confirmed.
- **`/management/users/<uuid:pk>/reset-password/`** — reset the password.
- **`/management/users/<uuid:pk>/toggle-active/`** — block / unblock the account (FR-AUTH-005).
- **`/management/users/<uuid:pk>/verify-email/`** — mark the address confirmed by hand; see
  [Confirming an email address](#confirming-an-email-address-fr-auth-002) below.

**How the administrator reset works.**

1. **Verify who you are talking to first.** An email address is only an identifier — the platform
   confirms that its owner can *receive mail there*, not that they are who they claim to be. Check
   the application documents or call the university back before you reset anything. The platform
   cannot do this for you.
2. Open the reset form and give a **reason** — it is mandatory and goes into the audit log
   (FR-AUD-002).
3. Leave **New password** empty and the system generates a strong temporary password. Fill it in
   only if the user needs something short enough to read out over the phone or hand over in person.
4. The password is shown **once**, on the result page. It is deliberately not stored anywhere: not
   in the audit entry, not in the application log, not in a flash message (TZ §21 — "no passwords or
   tokens in logs"), and it is **never emailed** — if the mailbox worked, self-service would have been
   the right path in the first place. If you navigate away without copying it, reset again.
5. Get the temporary password to the user through some channel other than this platform (phone,
   in person) and tell them to change it immediately at **`/accounts/password/`**. The user also gets
   an in-cabinet + email *"Your password was reset"* notification — though if their mailbox is the
   problem, only the in-cabinet copy will actually reach them.

**Who may reset whom.** An ordinary administrator can reset team and judge passwords, but **not**
another administrator's or a superadministrator's — that would be a direct route to taking over the
account, so only a superadministrator can. Nobody resets their own password from this screen; use
`/accounts/password/`. This is enforced on the server, not by hiding the button.

**Where it shows up.** Every reset appears in `/management/audit/` with the actor, the target
account, the reason and the timestamp — but never the password itself.

**Side effects worth warning the user about.** Changing a password invalidates Django's
session-auth hash, so the user is signed out of every device they were logged in on — do not do this
in the middle of an oral round. On the other hand, a reset also **clears any django-axes lockout**
on that account: if the user locked themselves out with five wrong attempts, the new password works
immediately instead of failing for another 15 minutes with no visible reason.

## Confirming an email address (FR-AUTH-002)

Registration sends a confirmation link, and an **unconfirmed** account can still sign in and use its
cabinet — it just cannot submit a team or judge application until the address is confirmed. Most
people confirm themselves by clicking the link, or from inside their cabinet at `/accounts/verify/`
(which also lets them correct a mistyped address and resend the link).

**`/management/users/<uuid:pk>/verify-email/`** (POST, on the account card) is the administrator's
way around the same failure mode as the password reset above: a mailbox that is dead, full, or was
mistyped and will never deliver the confirmation link either. Give a **reason** — mandatory, audited
as `user.email_verified` with who did it and why. This is **one-way only**: there is no "unconfirm"
button, since silently taking away someone's ability to submit with nothing on screen to explain it
would look like a broken form, not a deliberate block (blocking the whole account, below, is the
tool for that). The same privilege rule as password reset applies — an ordinary administrator cannot
confirm another administrator's or a superadministrator's address.

## The outgoing mail log

**`/management/emails/`** lists every email the platform has queued, sent, or failed to send —
reachable from the sidebar under *Oversight*, right after *Audit log*. Filter by status or by
template, and a 24-hour summary banner answers "is mail actually going out right now" at a glance.
A failed row gets a **Retry** button, which re-queues it (`enqueue()` re-renders the message from
scratch, so a confirmation or reset link mailed this way still carries a valid token — nothing
secret survives between the failed attempt and the retry).

What you will **not** find here is the text of any email: `EmailLog` deliberately has no `body`
column (TZ §21 — a confirmation or reset link is a live token, and this log is readable by any
administrator). Only the template name and non-secret context are kept; the actual message is
rendered again at send time. In development, nothing here actually leaves the machine — every send
is caught by **mailpit** (`make up` starts it) and readable at `http://127.0.0.1:8025`.

## Blocking an account (FR-AUTH-005)

The same user card carries **Block / Unblock** (`/management/users/<pk>/toggle-active/`). Blocking
sets `is_active=False`: the account can no longer log in, but all of its data and history are kept —
this is a suspension, not a deletion.

- A **reason is mandatory** and is written to the audit log as `user.blocked` / `user.unblocked`.
- The user gets a notification either way (*"Your account was blocked"* / *"…was unblocked"*).
- Unblocking also clears any accumulated django-axes lockout, so the user can log in right away.
- The same privilege rule applies as for password reset: an ordinary administrator cannot block
  another administrator or a superadministrator, and nobody can block themselves (that would lock
  the panel).

This is the intended answer to "somebody registered with an email address that isn't theirs": block
the account, then reject the application with a reason.

## Other admin-only utilities

- **`/management/audit/`** — read-only `AuditLog` viewer (actor, action, before/after JSON, reason,
  IP/user-agent, timestamp) — this is the record of every action described above; it cannot be
  edited or deleted (append-only, FR-AUD-003).
