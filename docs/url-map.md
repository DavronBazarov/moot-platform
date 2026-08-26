# URL map

Generated from `config/urls.py` and the `urls.py` / `management_urls.py` / `file_urls.py` /
`report_urls.py` files it includes. All prefixes below are mounted at the site root (no shared
`/en/` or `/api/` prefix — TZ §14.2/§26 explicitly forbids a REST API / SPA).

Access column legend: **Public** = no login required · **Logged in** = any authenticated account,
regardless of role · **Team** = logged-in user with `role=team` (the team representative) ·
**Judge** = `role=judge` · **Admin** = `role=admin` or `role=superadmin` (or any Django superuser) ·
**Token** = no login, a single-use/time-limited signed link instead.

Every route in the Admin-access rows below is additionally gated server-side by
`RoleRequiredMixin`/`role_required` (`apps/common/permissions.py`) — hiding a button in a template
is never the only protection (TZ §18.2, CLAUDE.md invariant 3).

## Public / open portal

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/` | `config.urls` (`content.views.HomeView`) | Home page: current season status, deadlines, news, CTA |
| `/news/`, `/news/<slug>/` | `apps.content.urls` | News list / detail |
| `/documents/` | `apps.content.urls` | Official public documents (rules, regulations) |
| `/media/...` (gallery) | `apps.content.urls` `MediaListView` | Photo/video/livestream gallery |
| `/sponsors/` | `apps.content.urls` | Sponsors page |
| `/opportunities/` | `apps.content.urls` | Grants/internships/opportunities board |
| `/about/`, `/contact/`, `/faq/` | `apps.content.urls` | Informational pages — text comes from `SitePage`, edited at `/management/pages/` |
| `/rules/`, `/calendar/` | `apps.content.urls` | Document list / deadline timeline, both driven by their own models |
| `/case/` | `apps.cases.urls` | Published case (fabula) page |
| `/clarifications/` | `apps.cases.urls` | Published official clarifications |
| `/results/` | `apps.results.urls` | Public results — only shows `Published` season results |
| `/certificates/verify/` | `apps.certificates.urls` | Certificate verification — accepts either the unguessable `verification_code` (from the QR) or the sequential `serial_number` (e.g. `IDL-2026-C00047`) |
| `/certificates/download/<code>/` | `apps.certificates.urls` | Certificate PDF download — accepts **only** the unguessable `verification_code`, never the sequential serial number, so the PDFs cannot be enumerated (`get_certificate_by_code`); returns 404 for an unknown or revoked certificate |
| `/register/team/` | `apps.teams.urls` | Team representative account signup |
| `/register/judge/` | `apps.judges.urls` | Judge account signup |
| `/healthz/` | `config.urls` | Plain JSON health check (no auth) — used by the Docker healthcheck |

## Authentication

All routes below live inside `i18n_patterns` under the `accounts/` prefix (`apps.accounts.urls`,
`app_name="accounts"`) — a mailed link therefore already carries the recipient's own language
prefix and lands without a redirect.

| Prefix | URL name | Access | Purpose |
|---|---|---|---|
| `/accounts/login/` | `accounts:login` | Public | Session login — the username field is the **email address** |
| `/accounts/logout/` | `accounts:logout` | Public | Session logout |
| `/accounts/password/` | `accounts:password-change` | Logged in | Change your own password |
| `/accounts/password/done/` | `accounts:password-change-done` | Logged in | Confirmation screen after a change |
| `/accounts/password/reset/` | `accounts:password-reset` | Public | Self-service reset — request a mailed link (rate-limited, FR-AUTH-003) |
| `/accounts/password/reset/done/` | `accounts:password-reset-done` | Public | "Check your inbox" confirmation screen |
| `/accounts/password/reset/<uidb64>/<token>/` | `accounts:password-reset-confirm` | Token | Choose a new password from the mailed link |
| `/accounts/password/reset/complete/` | `accounts:password-reset-complete` | Public | Reset finished, sign in with the new password |
| `/accounts/verify/` | `accounts:verify-email-status` | Logged in | "Is my address confirmed" status page, with the resend/change forms |
| `/accounts/verify/resend/` | `accounts:verify-email-resend` | Logged in | POST — send the confirmation link again (rate-limited) |
| `/accounts/verify/change/` | `accounts:email-change` | Logged in | POST — move the account to a corrected address; restarts confirmation |
| `/accounts/verify/<uidb64>/<token>/` | `accounts:verify-email` | Token | The confirmation link from the mail — deliberately open to anonymous visitors |
| `/accounts/google/start/` | `google_oauth:start` | Public, **POST only** | Begins the Google sign-in redirect. GET would be a login-CSRF vector, so it is a form |
| `/accounts/google/callback/` | `google_oauth:callback` | Public | Where Google returns. **Outside `i18n_patterns`** — Google matches `redirect_uri` byte for byte |

> An **unconfirmed** account can sign in and use its cabinet; only *submitting* a team or judge
> application is gated on confirmation (FR-AUTH-002). A forgotten password is normally self-service
> above; an administrator can also reset one at `/management/users/<uuid:pk>/reset-password/` when a
> mailbox is unreachable — see `docs/tz-chetlashish.md`.
>
> The two `google_oauth:` routes live in their **own namespace**, not in `accounts:`. One
> `app_name` cannot be mounted twice: the first `include()` in the list wins the whole namespace,
> and every `accounts:login` reverse would silently break. They also carry no language prefix, for
> the reason in the table. With `GOOGLE_OAUTH_CLIENT_ID` unset both return **404** and the button
> is not rendered.
>
> ⚠️ The three literal `verify/…` routes are registered **before** the `verify/<uidb64>/<token>/`
> route in `apps/accounts/urls.py`: a `<str:uidb64>` converter would otherwise swallow `resend` and
> `change` as if they were a `uidb64` value.

## Team cabinet (`role=team`)

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/team/` | `apps.teams.urls` | Team dashboard |
| `/team/apply/`, `/team/edit/` | `apps.teams.urls` | Application form (create/edit) |
| `/team/members/...` | `apps.teams.urls` | Team member CRUD (2–4 students) |
| `/team/coach/` | `apps.teams.urls` | Coach info (max 1) |
| `/team/submit/` | `apps.teams.urls` | Submit application for review |
| `/team/change-requests/...` | `apps.teams.urls` | Post-approval change requests |
| `/team/questions/` | `apps.cases.urls` | Submit / view clarification questions |
| `/team/memorandums/` | `apps.memorandums.urls` | Memorandum overview (Claimant + Respondent) |
| `/team/memorandums/<side>/upload/` | `apps.memorandums.urls` | Upload a new memorandum version |
| `/team/memorandums/<side>/versions/` | `apps.memorandums.urls` | Version history |
| `/team/memorandums/<side>/ai-declaration/` | `apps.memorandums.urls` | AI-use declaration form |
| `/team/schedule/` | `apps.oral_rounds.urls` | Team's oral round schedule |
| `/team/appeals/`, `/team/appeals/new/` | `apps.appeals.urls` | Submit / list appeals |
| `/team/results/` | `apps.results.urls` | Team's own result detail |

## Judge cabinet (`role=judge`)

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/judge/` | `apps.judges.urls` | Judge dashboard |
| `/judge/profile/`, `/judge/expertise/...`, `/judge/documents/...`, `/judge/availability/...` | `apps.judges.urls` | Application profile sections |
| `/judge/submit/` | `apps.judges.urls` | Submit judge application |
| `/judge/conflicts/`, `/judge/conflicts/<pk>/confirm/` | `apps.judges.urls` | Conflict-of-interest declarations |
| `/judge/assignments/`, `/judge/assignments/<pk>/` | `apps.written_evaluations.urls` | Written evaluation list + scoring sheet |
| `/judge/rounds/`, `/judge/rounds/<pk>/evaluate/<team_id>/` | `apps.oral_rounds.urls` | Oral round list + scoring sheet |

## Oral round timer operator (token-only, no login — §6.6)

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/timer/<round_id>/<token>/` | `apps.oral_rounds.urls` | Operator timer console (link issued by an admin, time-limited) |
| `/timer/<round_id>/<token>/state/` | `apps.oral_rounds.urls` | Poll current timer state (HTMX) |
| `/timer/<round_id>/<token>/action/` | `apps.oral_rounds.urls` | Start/pause/resume/finish/reset a timer segment |

## Protected file downloads (permission-checked, never a raw `/media/` URL)

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/files/members/<member_id>/<doc_type>/` | `apps.teams.file_urls` | Team member's student-status document |
| `/files/change-requests/<pk>/` | `apps.teams.file_urls` | Change-request supporting document |
| `/files/judge-documents/<pk>/` | `apps.judges.file_urls` | Judge's CV/diploma/certificate upload |
| `/files/memorandums/<pk>/<kind>/` | `apps.memorandums.file_urls` | Memorandum version file (PDF or editable), by kind |
| `/files/assignments/<assignment_id>/memorandum.pdf` | `apps.written_evaluations.file_urls` | Anonymized memorandum PDF as seen by the assigned judge |

## Admin / management panel (`role=admin` or `role=superadmin`, prefix `/management/...`)

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/management/` | `apps.common.urls` | Dashboard (headline counts, quick links) |
| `/management/seasons/...` | `apps.competitions.urls` | Season CRUD, deadlines, archive |
| `/management/news/...`, `/management/documents/...`, `/management/media/...`, `/management/sponsors/...`, `/management/opportunities/...` | `apps.content.management_urls` | Public-portal content CRUD |
| `/management/faq/...` | `apps.content.management_urls` | FAQ items — full CRUD |
| `/management/pages/`, `/management/pages/<slug>/edit/` | `apps.content.management_urls` | The four fixed pages (about, contact, faq, home-hero). Edit only — the slug is a `TextChoices` value because the route is hardcoded in the navigation |
| `/management/settings/` | `apps.content.management_urls` | Site settings (organizer name, contact details, social links) — **superadministrator only**; the single row backs the footer, contact page and home page |
| `/management/teams/...` | `apps.teams.management_urls` | Team application review, status transitions, code override, change-request decisions |
| `/management/institutions/...` | `apps.institutions.management_urls` | Institution directory + duplicate merge |
| `/management/judges/...` | `apps.judges.management_urls` | Judge application review, workload, suspend/reinstate, conflicts overview |
| `/management/cases/...` | `apps.cases.management_urls` | Case file versions/publish, clarification questions & batches |
| `/management/memorandums/...` | `apps.memorandums.management_urls` | Submission monitoring, penalty override, late exception, deadline extension, anonymity status |
| `/management/written-evaluations/...` | `apps.written_evaluations.management_urls` | Judge assignment, reassignment, scores overview, reopen evaluation |
| `/management/rounds/...` | `apps.oral_rounds.management_urls` | Stages, pairings, rounds, venues, round judges, timers, operator links, finalize |
| `/management/appeals/...` | `apps.appeals.management_urls` | Appeal review, status decisions, penalties, evidence download |
| `/management/results/...` | `apps.results.management_urls` | Calculate/advance results workflow, awards |
| `/management/certificates/...` | `apps.certificates.management_urls` | Certificate generation (single/bulk), revocation, templates |
| `/management/users/` | `apps.accounts.management_urls` | User list (search by email/name, filter by role and status) |
| `/management/users/<uuid:pk>/` | `apps.accounts.management_urls` | User card, including email-confirmation status |
| `/management/users/<uuid:pk>/reset-password/` | `apps.accounts.management_urls` | Administrator password reset (POST) — reason required, audited (`user.password_reset`), one-time password shown once, django-axes lockout cleared |
| `/management/users/<uuid:pk>/toggle-active/` | `apps.accounts.management_urls` | Block / unblock an account (POST, FR-AUTH-005) — reason required, audited (`user.blocked` / `user.unblocked`) |
| `/management/users/<uuid:pk>/verify-email/` | `apps.accounts.management_urls` | Mark an address confirmed by hand (POST, FR-AUTH-002) — reason required, audited (`user.email_verified`), one-way only (no "unconfirm") |
| `/management/emails/` | `apps.notifications.management_urls` | Outgoing-mail log (`EmailLog`) — filter by status/template, 24h queued/sent/failed summary |
| `/management/emails/<uuid:pk>/retry/` | `apps.notifications.management_urls` | Re-queue a `failed` email (POST) — no-op with a message for any other status |
| `/management/audit/...` | `apps.audit.management_urls` | Read-only audit log viewer |
| `/management/reports/...` | `apps.common.report_urls` | Reports hub, XLSX downloads, cross-season statistics |

> Both `/management/users/...` write routes above refuse (403) when the actor targets themselves,
> and an ordinary `admin` may not touch an `admin`/`superadmin`/superuser account (this includes
> `verify-email/`) — only a `superadmin` may. Enforced server-side.

## Notifications (any authenticated user)

| Prefix | App / urls file | Purpose |
|---|---|---|
| `/notifications/` | `apps.notifications.urls` | In-cabinet notification list |
| `/notifications/mark-all-read/`, `/notifications/<pk>/read/` | `apps.notifications.urls` | Mark as read |

## System

| Prefix | Purpose |
|---|---|
| `/django-admin/` | Django's built-in admin site (superuser-only; not the organizing-committee panel, which is `/management/`) |
| `/healthz/` | Health check |

## Note on unused/empty stubs

`apps/audit/urls.py` and `apps/institutions/urls.py` both define `urlpatterns = []` — there is
deliberately no public-facing UI for raw audit records or institutions (both are admin-only, reached
through `/management/audit/` and `/management/institutions/`). Neither empty file is included in
`config/urls.py`, since there is nothing in them to include.

**Note on stale docstrings:** several `urls.py` / `management_urls.py` files (e.g.
`apps/appeals/urls.py`, `apps/cases/management_urls.py`, `apps/oral_rounds/management_urls.py`,
`apps/common/report_urls.py`, and others) carry a module docstring claiming they are "not yet wired
into `config/urls.py`." This is leftover text from when the apps were built in parallel by separate
agents before final integration — as of this codebase, `config/urls.py` already includes every one
of them. The docstrings are simply out of date and can be ignored (or cleaned up separately); they do
not indicate a real routing gap.
