# Acceptance checklist (TZ §25)

Criteria 1-25 below are copied from TZ §25 ("Qabul qilish mezonlari"), plus two additions (26, 27). Each
has a short note on where in the running app (or test suite) to verify it. This list is meant to be
walked through live, against a deployed environment, as the final MVP acceptance gate — it is the
same order as §24.5's end-to-end scenario (season → registration → codes → case → memoranda →
assignment → evaluation → rounds → results → certificates).

> **Criteria 26 and 27 are additions**, not part of TZ §25: the administrator-driven password reset
> (which stays alongside the self-service one, because it is the only recovery when the mailbox
> itself is unreachable) and the account blocking required by TZ FR-AUTH-005, which had never been
> implemented before. Everything else follows §25 as written. The remaining deviations from the
> specification — Google Sign-In, and the email-normalisation rules — are recorded in
> [`docs/tz-chetlashish.md`](tz-chetlashish.md).

- [ ] **1. All main roles can log in.** Log in at `/accounts/login/` as a team representative, a
      judge, an administrator, and a superadmin account; confirm each reaches their own cabinet
      (`/team/`, `/judge/`, `/management/`) without error. The username field is the **email
      address**; type the same account's address in two different letter cases
      (`alice@example.com` and `ALICE@Example.com`) and confirm both log in.
- [ ] **2. Permissions pass their tests.** Run `make test` (permission tests, TZ §24.3 / PLAN task
      92); manually confirm a `team`-role user gets `403 Forbidden` on any `/management/...` URL and
      a `judge`-role user cannot open another judge's `/judge/assignments/<pk>/`.
- [ ] **3. A team can fully submit its application.** `/register/team/` → `/team/apply/` → add
      2–4 members (`/team/members/add/`) → add a coach (`/team/coach/`) → `/team/submit/`
      (`apps.teams.services.submit_team`) reaches `Submitted` status.
- [ ] **4. Admin approves the application and a code is issued.** `/management/teams/<pk>/` →
      **Start Review** → **Approve** (`apps.teams.services.approve_team`) sets status `Approved` and
      auto-assigns an `IDL-YYYY-XNNNN` anonymous code (`assign_anonymous_code`); visible on the team
      detail page and in the team's own `/team/` dashboard.
- [ ] **5. Judge application and approval work.** `/register/judge/` → complete profile/expertise/
      documents/availability → `/judge/submit/`; admin reviews at `/management/judges/<pk>/` →
      **Approve** (`apps.judges.services.approve_judge`).
- [ ] **6. Case and clarifications get published.** `/management/cases/add/` → **Publish**
      (`publish_case_file`) makes it visible at `/case/`; a clarification batch created at
      `/management/cases/batches/add/` and published (`publish_batch`) appears at
      `/clarifications/` and notifies every approved team at once (FR-CLA-004).
- [ ] **7. Both memorandum types upload.** As a team: `/team/memorandums/claimant/upload/` and
      `/team/memorandums/respondent/upload/`, each accepting a PDF + editable (DOCX/DOC) pair.
- [ ] **8. File type, size, and antivirus checks work.** Try uploading a non-PDF as the "PDF" slot,
      a file over the season's `max_memorandum_mb` limit, and a filename missing the anonymous code
      — all rejected client-request-side by `upload_version`'s validation. With `CLAMAV_ENABLED=true`
      and the `clamav` container/profile running, confirm `MemorandumVersion.malware_scan_status`
      moves from `pending` to `clean` (or `infected` for an EICAR test file) after `scan_version`
      runs.
- [ ] **9. Late penalty and the 24-hour rule work.** Upload a memorandum after its deadline and
      confirm `penalty_points` matches the BR-PEN formula (see `docs/business-formulas.md` §1);
      confirm a memorandum submitted more than 24 hours late is rejected with the team marked
      `written_stage_disqualified`, and that an admin-granted late exception
      (`/management/memorandums/<pk>/exception/`) lifts the block.
- [ ] **10. Judges are auto-assigned in roughly equal numbers.** `/management/written-evaluations/
      assign/` (`assign_judges`) — confirm every submitted memorandum gets exactly 2 judges, no
      judge exceeds `max_written_assignments`, and no judge with a declared conflict is assigned to
      that team.
- [ ] **11. A judge evaluates a memorandum anonymously.** `/judge/assignments/<pk>/` must show only
      the team's anonymous code, never the team or institution name; the memorandum PDF served at
      `/files/assignments/<assignment_id>/memorandum.pdf` must also be free of identifying content.
- [ ] **12. The two-judge average is calculated correctly.** After both assigned judges submit,
      check `apps.written_evaluations.services.memorandum_written_score` — average of the two totals
      minus the penalty, floored at 0 (see `docs/business-formulas.md` §2 for a worked example).
- [ ] **13. Round schedule and random pairing work.** `/management/rounds/stages/<pk>/generate/
      random/` (qualifying stage) pairs teams while separating same-institution teams and avoiding
      repeat matchups where possible; `/management/rounds/rounds/<pk>/schedule/` sets date/time and
      venue, visible to teams at `/team/schedule/` and judges at `/judge/rounds/`.
- [ ] **14. The timer resumes correctly after a reload.** Start a segment at `/timer/<round_id>/
      <token>/`, reload the page mid-segment, and confirm the displayed elapsed time matches server
      time (`apps.oral_rounds.services.elapsed_seconds`, computed from `started_at`/
      `paused_seconds`, not client-side JS state).
- [ ] **15. Oral scores are calculated.** `/judge/rounds/<pk>/evaluate/<team_id>/` submits the 5×15
      criteria (`submit_oral_evaluation`); `round_team_average` then averages all judges' totals per
      team for that round.
- [ ] **16. The 30/70 ranking works correctly.** `/management/results/calculate/`
      (`calculate_season_results`) — spot-check one team's `TeamSeasonResult` against the worked
      example in `docs/business-formulas.md` §4.
- [ ] **17. The appeal process works.** `/team/appeals/new/` → admin reviews at `/management/
      appeals/<pk>/` and moves it through `Under Review` → `Satisfied`/`Rejected` (`set_appeal_status`),
      optionally attaching a `Penalty` (`apply_penalty`) that is reflected in results (§4's
      `extra_penalties`).
- [ ] **18. Results only appear once admin publishes them.** Confirm `/results/` (public) shows
      nothing for a season still at `Calculated`/`Under Review`/`Approved`, and appears only after
      `/management/results/advance/` reaches `Published` (`set_results_status`).
- [ ] **19. Certificate PDF and QR verification work.** `/management/certificates/generate/` issues
      a PDF with an embedded QR code pointing at `/certificates/verify/?code=...`; scanning it (or
      manually visiting `/certificates/verify/` with the serial number) confirms the certificate.
- [ ] **20. The Opportunities information page works.** Public `/opportunities/` lists entries
      managed at `/management/opportunities/`.
- [ ] **21. Email notifications are delivered (TZ §25, criterion 21).** Trigger any status change
      that calls `notify_user` (team approval, judge assignment, appeal decision, etc.). Then check
      **both** channels, because one call feeds both: log in as the recipient and confirm a new
      **unread** entry at `/notifications/` (FR-NOT-002), and open `/management/emails/` and confirm
      the matching row reached `sent` with a `Message-ID`. In development the message itself is
      readable in mailpit at http://127.0.0.1:8025. Confirm it arrives **in the recipient's
      language**, not the language of the administrator who triggered it.
- [ ] **21a. A dead relay does not break the platform.** Stop the `mailpit` container (or point
      `EMAIL_HOST` at nothing) and approve a team. The action must still succeed, the in-cabinet
      notification must still appear, and `/management/emails/` must show the row as `failed` with
      the SMTP error and a working **Retry** button.
- [ ] **22. The audit log records important changes.** After any of the above admin actions, check
      `/management/audit/` for a matching `AuditLog` entry (actor, action, before/after, reason where
      applicable) — see FR-AUD-002's list of mandatory-logged actions.
- [ ] **23. A backup deploy configuration exists.** `deploy/backup.sh` + the documented cron entry in
      `docs/backup-restore.md`; confirm a manual run produces a dated `.sql.gz` in `backups/daily/`.
- [ ] **24. Production runs over HTTPS.** `config/settings/production.py` sets
      `SECURE_SSL_REDIRECT=True`; confirm a TLS-terminating proxy sits in front of the stack (see the
      caveat in `docs/deploy.md` — the checked-in `deploy/nginx.conf` alone does not terminate TLS)
      and that `http://` requests redirect to `https://`.
- [ ] **25. The English UI is usable on mobile and desktop.** `LANGUAGE_CODE = "en-us"`; manually
      check key pages (home, team dashboard, judge scoring sheet, timer operator console) at a
      mobile viewport width and a desktop width — Tailwind's responsive utility classes should keep
      layouts usable at both.
- [ ] **26. An administrator can reset a password (addition, not in TZ §25).** As an administrator,
      open `/management/users/`, find an account by email address, and reset its password at
      `/management/users/<pk>/reset-password/` with a reason. Confirm: the temporary password is
      shown **once** on the result page; `/management/audit/` has a matching entry carrying the
      reason but **no password** anywhere in it (TZ §21); the target user has a *"Your password was
      reset"* notification; the new password works at `/accounts/login/` and can be changed at
      `/accounts/password/`. Then confirm the privilege boundary: a plain `admin` account gets **403**
      when trying to reset a `superadmin`'s password.
- [ ] **27. An administrator can block an account (TZ FR-AUTH-005, previously unimplemented).**
      From the same user card, block an account with a reason at
      `/management/users/<pk>/toggle-active/`; confirm it can no longer log in, that
      `/management/audit/` shows `user.blocked` with the reason, and that the user has a
      *"Your account was blocked"* notification. Unblock it and confirm login works again.
