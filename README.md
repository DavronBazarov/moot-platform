# International Digital Law Moot Platform

Official electronic platform for the "International Digital Law Moot" competition (Tashkent State University of Law).

Stack: Python 3.13 · Django 5.2 LTS · PostgreSQL 17 · Redis/Celery · HTMX 2 · Tailwind CSS 4 · Docker Compose.

## Local development

```bash
cp .env.example .env   # set DJANGO_SECRET_KEY
make up                # web on :8350, mailpit UI on :8351
make migrate
```

## Quality checks

```bash
make check   # ruff + migration check + pytest
```

Project rules: see `CLAUDE.md`. Implementation roadmap: see `PLAN.md`.
Requirements source: technical specification (TZ) — see project documentation.
