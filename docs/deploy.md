# Deployment

## Prerequisites

- A server running **Ubuntu Server 24.04 LTS** (TZ §14.7) or any Linux host with Docker.
- **Docker Engine + Docker Compose plugin** (`docker compose`, not the old `docker-compose`).
- A domain name pointed at the server, **or** an internal/LAN address for LAN-only deployments
  (the reference LAN deployment uses port `:8350`, see below).
- A TLS certificate / reverse proxy in front of the stack if serving over the public internet — see
  [Nginx / TLS](#nginx--tls) below; production settings assume HTTPS is terminated somewhere.

> **No mail infrastructure is required.** The platform sends no email: there is no SMTP relay, no
> `EMAIL_*` setting and no outgoing-mail queue. Users are identified by phone number and every
> message is delivered as an in-cabinet notification. See `docs/tz-chetlashish.md`.

## Environment variables

Copy `.env.example` to `.env` and fill in real values. `.env` is loaded via `django-environ`
(`env_file: .env` in both compose files) and is never committed to git.

| Variable | Used by | Purpose / notes |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Django | `config.settings.local` for dev, `config.settings.production` for prod |
| `DJANGO_SECRET_KEY` | Django | Required, no default — generate a long random value for production |
| `DJANGO_ALLOWED_HOSTS` | Django | Comma-separated list of hostnames the app will answer for |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Django | Comma-separated origins (with scheme) allowed to POST — must include the production `https://` URL |
| `DATABASE_URL` | Django (`env.db`) | `postgres://user:pass@host:5432/dbname` |
| `REDIS_URL` | Django, Celery | Used for both cache backend and Celery broker/result backend |
| `CLAMAV_HOST` / `CLAMAV_PORT` | `apps.memorandums.tasks` | ClamAV daemon connection for the malware scan Celery task |
| `CLAMAV_ENABLED` | `apps.memorandums.tasks._clamav_scan` | **Not listed in `.env.example` but read by `config/settings/base.py` (`env.bool`, default `False`)** — must be set to `true` in production, otherwise every uploaded memorandum is treated as pre-scanned "clean" without ever contacting ClamAV. See the note at the end of this document. |
| `SENTRY_DSN` | — | Present in `.env.example` and the TZ env list, but **no Sentry SDK is wired up in the codebase yet** (PLAN task 98, "Monitoring", is still open in F11). Setting it currently has no effect. |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `docker-compose.prod.yml` only | Production Postgres container credentials; `POSTGRES_PASSWORD` has no default and compose will refuse to start without it |
| `NGINX_PORT` | `docker-compose.prod.yml` only | Host port Nginx binds to (defaults to `8350`) |

The TZ (§31) also lists `STORAGE_BACKEND`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
`AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ENDPOINT_URL` for an optional S3/MinIO object storage backend.
The current codebase does not implement this — `config/settings/production.py` hard-codes
`FileSystemStorage`, and files live on Docker volumes (`private_media`, `media`, `staticfiles`) on
the host. This is a deliberate simplification for the initial production rollout, not a bug; treat
S3/MinIO as a future enhancement if off-host object storage becomes necessary.

## Production stack (`docker-compose.prod.yml`)

Services: `db` (postgres:17-alpine), `redis`, `web` (Gunicorn), `worker` (Celery worker), `beat`
(Celery beat), `clamav`, `nginx` (reverse proxy + static/media serving).

```bash
cp .env.example .env
# edit .env: DJANGO_SETTINGS_MODULE=config.settings.production, real SECRET_KEY,
# ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, DATABASE_URL/POSTGRES_*, CLAMAV_ENABLED=true

docker compose -f docker-compose.prod.yml up -d --build
```

### First run — migrate / createsuperuser / collectstatic

The `web` service's command already runs migrations and `collectstatic` automatically on every
start:

```yaml
command: >
  sh -c "python manage.py migrate --noinput &&
         python manage.py collectstatic --noinput &&
         gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4 --timeout 120"
```

So there is nothing to run manually for schema setup or static files on first boot (or on any
subsequent deploy — migrations are idempotent). The one manual step is creating the first
administrator account, since no seed superuser is created automatically:

```bash
docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
```

`createsuperuser` uses **`phone`** as the username field (`AUTH_USER_MODEL = "accounts.User"`,
`USERNAME_FIELD = "phone"`) and automatically sets `role=superadmin`, `is_staff=True`,
`is_superuser=True` (see `apps/accounts/managers.py`). Pass the number in the normalized form, with
no spaces:

```bash
docker compose -f docker-compose.prod.yml exec web \
    python manage.py createsuperuser --phone +998901234567
```

Only Uzbek numbers are accepted and everything is stored as `+998XXXXXXXXX` — a database
`CheckConstraint` enforces that shape, so a differently formatted value is rejected outright rather
than saved. Interactive input is normalized for you (`90 123 45 67`, `998901234567`, `8 90 123 45 67`
all resolve to the same number); the `--phone` flag in non-interactive mode is safest with the
canonical form.

**Keep the output of the first `migrate` run.** The migration that introduces the phone field prints
the accounts it had to fill with a placeholder number; those accounts cannot log in until an
administrator gives them their real number.

The `web` container also exposes `GET /healthz/` (plain `{"status": "ok"}` JSON, no auth), which
the compose healthcheck and any external uptime monitor should poll.

### Nginx / TLS

`deploy/nginx.conf` is a plain HTTP (port 80) reverse proxy: it serves `/static/` and the **public**
`/media/` directory directly, sets baseline security headers (`X-Content-Type-Options`,
`X-Frame-Options`, `Referrer-Policy`, a conservative `Content-Security-Policy`), and proxies
everything else to `web:8000`. It does **not** terminate TLS itself — there is no `listen 443 ssl`
server block or certificate configuration in the file.

`config/settings/production.py` sets `SECURE_SSL_REDIRECT = True` and
`SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, i.e. it assumes HTTPS is already
terminated in front of the app and that the terminator forwards `X-Forwarded-Proto: https`. In
practice this means one of:

- Put another TLS-terminating reverse proxy (e.g. a second Nginx, Caddy, or a cloud load balancer)
  in front of the `nginx` container in `docker-compose.prod.yml`, forwarding `X-Forwarded-Proto`; or
- Extend `deploy/nginx.conf` with a `listen 443 ssl` block and real certificates (e.g. via
  `certbot`), which is not currently checked into the repo.

Either way, **HTTPS is a deployment-time requirement** (TZ §25 acceptance criterion 24: "Production
works over HTTPS") that this repo's Nginx config alone does not satisfy out of the box — plan for
one of the two options above before going live on the public internet. For a LAN-only deployment
without a public certificate this is commonly accepted as-is (see below).

Private files (memoranda, judge documents, certificates before generation, etc.) are **never**
served by Nginx — `private_media` is mounted only into `web`/`worker`, not into `nginx`, and access
always goes through a permission-checking Django view (see `apps/*/file_urls.py` / `file_views.py`).

### Rate limiting

Beyond django-axes' login lockout (TZ §18.7, `AXES_FAILURE_LIMIT=5`, 15-minute cooloff), a small
custom `apps.common.middleware.RateLimitMiddleware` (in `MIDDLEWARE`, backed by the `REDIS_URL`
cache) throttles other sensitive endpoints per client IP:

| Path prefix | Method | Limit |
|---|---|---|
| `/register/` | POST | 10 / hour |
| `/accounts/password-reset/` | POST | 5 / hour |
| `/team/questions/` | POST | 20 / hour |
| `/team/memorandums/` | POST | 30 / hour |
| `/team/appeals/` | POST | 10 / hour |
| `/certificates/verify/` | GET | 60 / 10 min |

A client that exceeds a limit gets a plain `429 Too Many Requests`. If the cache backend is
unreachable, the middleware fails open (does not block) rather than taking the site down — so this
is a best-effort throttle, not a hard guarantee, and depends on Redis being up.

> ⚠️ **The `/accounts/password-reset/` rule is dead.** Password reset by email was removed (see
> `docs/tz-chetlashish.md` §4.3) and that route no longer exists, so the rule matches nothing. It is
> harmless but misleading, and the two routes that replaced it — `/accounts/password/` (change your
> own password) and `/management/users/<pk>/reset-password/` (administrator reset) — are **not**
> throttled by this middleware today. The administrator route is behind an admin/superadmin
> permission check, and `/accounts/password/` requires the current password plus django-axes covers
> `/accounts/login/`, so this is not an open door — but the prefix list in
> `apps.common.middleware.RateLimitMiddleware` should be updated.

### LAN development stack (`docker-compose.yml`)

The dev compose file (`make up`) runs `web` with `runserver` bound to container port 8000, published
to host `:8350`. A `tailwind` service watches and rebuilds
`static/css/app.css` on change. ClamAV is behind the `scan` profile
(`docker compose --profile scan up -d`) since it is heavy and not needed for most dev work — when
disabled, `CLAMAV_ENABLED` defaults to `False` and the scan task short-circuits to `"clean"` (see
`apps/memorandums/tasks.py::_clamav_scan`).

For quick manual testing, `python manage.py seed_demo` (see the README quickstart) creates an
idempotent demo season with a full deadline set and one admin user — useful right after `make up` +
`make migrate` instead of building everything by hand through the admin panel.

### CI overview

`.github/workflows/ci.yml` runs on every push to `main` and every pull request, against ephemeral
`postgres:17` and `redis:7` service containers:

1. checkout, Python 3.13 setup (pip cache);
2. install WeasyPrint's system libraries (`libpango`, `libpangocairo`, `libgdk-pixbuf`, etc.);
3. `pip install -r requirements-dev.txt`;
4. lint — `ruff check .` and `ruff format --check .`;
5. migration check — `python manage.py makemigrations --check --dry-run`;
6. `pytest`;
7. Node 22 setup, `npm install && npm run build` (Tailwind CSS build);
8. `python manage.py collectstatic --noinput`.

This mirrors `make check` plus the Tailwind/collectstatic steps, so a green CI run is a reasonable
proxy for "safe to deploy."
