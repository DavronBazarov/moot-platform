# International Digital Law Moot Platform

Official electronic platform for the "International Digital Law Moot" international moot court
competition (Tashkent State University of Law). It runs the full season lifecycle: public portal,
team and judge registration, case/clarifications publication, memorandum submission with antivirus
scanning and late penalties, judge assignment and written evaluation, oral rounds with a server-side
timer, appeals, 30/70 results with tie-breaks, QR-verifiable certificates, notifications, XLSX
reports, a full audit log, and season archiving.

## Stack

| Layer | Technology |
|---|---|
| Language / framework | Python 3.13 · Django 5.2 LTS |
| Database | PostgreSQL 17 (psycopg3) |
| Frontend | Django Templates + HTMX 2 + Tailwind CSS 4 (CLI) + vanilla JS — **no SPA, no REST API** |
| Background jobs | Celery + Redis (worker + beat) |
| File security | ClamAV (antivirus scan), private (non-web-served) storage for all submitted documents |
| PDF / reports | WeasyPrint (certificates), openpyxl (XLSX exports), qrcode |
| Auth hardening | django-axes (login rate limiting / lockout), email login with confirmation and self-service password reset |
| Dev/prod runtime | Docker Compose, Gunicorn, Nginx, Whitenoise |

Architecture is a modular Django monolith (16 apps under `apps/`) with a strict
views → services → selectors → models layering; all scoring/penalty/ranking math runs server-side
using `Decimal`. See `CLAUDE.md` for the enforced project rules and `PLAN.md` for the implementation
roadmap (112 tasks, 13 phases).

## Quickstart (local development)

```bash
cp .env.example .env          # set DJANGO_SECRET_KEY at minimum
make up                       # builds & starts db, redis, web, worker, beat, tailwind
make migrate                  # apply database migrations
docker compose run --rm web python manage.py createsuperuser
```

To quickly get a working season to click around in, use the demo-seed management command instead
of (or in addition to) `createsuperuser` — it idempotently creates a demo season with a full set of
deadlines and one admin user:

```bash
docker compose run --rm web python manage.py seed_demo --admin-email admin@moot.uz --admin-password <password>
```

The app is then available at **http://localhost:8350** (or `http://192.168.100.250:8350` on the
LAN). Users sign in with an **email address**, confirm it through a link, and reset a forgotten
password by mail. In development every message is caught by the `mailpit` container and readable at
**http://127.0.0.1:8025** — nothing leaves the machine.

Useful `make` targets (see `Makefile`):

| Target | Purpose |
|---|---|
| `make up` | Build and start the dev stack (web, db, redis, worker, beat, tailwind watcher) |
| `make down` | Stop the dev stack |
| `make migrate` / `make makemigrations` | Run/create Django migrations inside the web container |
| `make sh` | Open a shell in the web container |
| `make test` | Run the pytest suite |
| `make check` | `ruff check` + `ruff format --check` + `makemigrations --check --dry-run` + `i18n_validate` + `pytest` (the same gate CI runs) |
| `make messages` | Rescan code/templates into the `uz`/`ru`/`en` `.po` catalogues |
| `make messages-compile` | Compile `.po` → `.mo` (restart `web` to pick them up) |

## Documentation

Detailed guides live under [`docs/`](docs/):

- [`docs/deploy.md`](docs/deploy.md) — production deployment, environment variables, Nginx/TLS, CI
- [`docs/backup-restore.md`](docs/backup-restore.md) — backup script, cron setup, restore procedure
- [`docs/rollar-boyicha-sinov.md`](docs/rollar-boyicha-sinov.md) — **o'zbekcha**: build a season from
  scratch and walk it from every seat, with copy-paste mock data for every form
- [`docs/tanishuv.md`](docs/tanishuv.md) — **o'zbekcha**: what the platform is and a hands-on tour of a full
  season from all four seats; start here if you are new to the project
- [`docs/admin-guide.md`](docs/admin-guide.md) — full season lifecycle walkthrough for organizers
- [`docs/judge-guide.md`](docs/judge-guide.md) — judge registration, written and oral evaluation
- [`docs/team-guide.md`](docs/team-guide.md) — team registration, memoranda, schedule, results
- [`docs/design-system.md`](docs/design-system.md) — tokens, layouts and copy-paste component patterns; read before writing any template
- [`docs/i18n.md`](docs/i18n.md) — the uz/ru/en setup, translation workflow, and the pitfalls to avoid
- [`docs/url-map.md`](docs/url-map.md) — URL prefixes, purpose, and required role, by app
- [`docs/business-formulas.md`](docs/business-formulas.md) — penalty, scoring, 30/70, tie-break formulas with worked examples
- [`docs/acceptance-checklist.md`](docs/acceptance-checklist.md) — the 25 TZ §25 acceptance criteria and how to verify each
- [`docs/tz-chetlashish.md`](docs/tz-chetlashish.md) — **o'zbekcha**: the formal record of every deviation from
  the technical specification (today: Google Sign-In, which the spec does not mention, and the
  email-normalisation rules); read it before touching authentication, notifications or contact fields

Project rules: see `CLAUDE.md`. Implementation roadmap: see `PLAN.md`. Requirements source: the
technical specification (TZ), `international_digital_law_moot_texnik_topshiriq (1).md`.
