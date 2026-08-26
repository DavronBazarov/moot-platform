# Deployment

## Prerequisites

- A server running **Ubuntu Server 24.04 LTS** (TZ §14.7) or any Linux host with Docker.
- **Docker Engine + Docker Compose plugin** (`docker compose`, not the old `docker-compose`).
- A domain name pointed at the server, **or** an internal/LAN address for LAN-only deployments
  (the reference LAN deployment uses port `:8350`, see below).
- A TLS certificate / reverse proxy in front of the stack if serving over the public internet — see
  [Nginx / TLS](#nginx--tls) below; production settings assume HTTPS is terminated somewhere.

> **An SMTP relay IS required.** Users are identified by their email address, they confirm it
> through a link (TZ FR-AUTH-002) and they reset forgotten passwords by mail (FR-AUTH-003). With no
> working relay nobody can complete registration on their own. Every event still also writes an
> in-cabinet notification, so the platform keeps working — but the outside channel is silent.
> See [Mail](#mail) below.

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

`createsuperuser` uses **`email`** as the username field (`AUTH_USER_MODEL = "accounts.User"`,
`USERNAME_FIELD = "email"`) and automatically sets `role=superadmin`, `is_staff=True`,
`is_superuser=True` (see `apps/accounts/managers.py`):

```bash
docker compose -f docker-compose.prod.yml exec web \
    python manage.py createsuperuser --email admin@moot.tsul.uz
```

The address is stored **entirely in lower case** — a database `CheckConstraint`
(`user_email_is_lowercase`) enforces that, so `Admin@Moot.TSUL.uz` is normalized on the way in and
signing in later works whichever way it is typed. Normalization has exactly one home,
`apps/common/email.py`.

A superuser created this way starts **unconfirmed** (`email_verified_at` is empty). That does not
block signing in or using the management panel — only submitting a team or judge application is
gated on confirmation, and an administrator can confirm any account from
`/management/users/<pk>/`.

The `web` container also exposes `GET /healthz/` (plain `{"status": "ok"}` JSON, no auth), which
the compose healthcheck and any external uptime monitor should poll.

### Mail

Outgoing mail leaves the project through exactly one module,
`apps/notifications/email.py`, and always through the Celery worker — never inside a web request,
so a slow or dead relay can never turn a successful action into a 500.

| Variable | Purpose |
|---|---|
| `EMAIL_HOST` / `EMAIL_PORT` | The relay. Dev defaults to the `mailpit` container on `1025`. |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Relay credentials. For Gmail this is the account address plus a 16-character **app password** (a normal account password will not work, and the account needs 2-step verification enabled). |
| `EMAIL_USE_TLS` | `false` for mailpit, `true` in production — `config/settings/production.py` defaults it to `true` so a forgotten variable cannot silently downgrade the connection. |
| `DEFAULT_FROM_EMAIL` | The envelope sender, e.g. `noreply@moot.tsul.uz`. |
| `SITE_BASE_URL` | Absolute base for the links inside messages, e.g. `https://moot.tsul.uz`. There is no `request` in the service layer, so this is where confirmation and reset links get their host. **Wrong value = links that go nowhere.** |
| `EMAIL_LOG_RETENTION_DAYS` | How long `EmailLog` rows are kept (default 180). |

### Deliverability

The envelope domain needs **SPF**, **DKIM** and a **DMARC** record, or university mailboxes will
bin the messages without a bounce. Gmail's SMTP relay signs with its own DKIM and has a **daily
limit of roughly 500 messages** — fine for a first season, not for a large mailing.

### Development

`make up` starts a `mailpit` container. Nothing leaves the machine: open
**http://127.0.0.1:8025** to read what was sent (from another host:
`ssh -L 8025:127.0.0.1:8025 <server>`). Both ports are bound to `127.0.0.1` on purpose — an open
SMTP relay must not appear on the LAN.

### Smoke test

```bash
docker compose run --rm web python manage.py shell -c "
from apps.accounts.models import User
from apps.notifications.services import notify_user
notify_user(User.objects.filter(is_superuser=True).first(), 'Test', 'Delivery check')"
```

Then check `/management/emails/`: the row should turn from `queued` to `sent` and carry a
`Message-ID` you can search for in the relay's own logs. A `failed` row shows the SMTP error, and
the **Retry** button re-queues it.

> `EmailLog` deliberately has **no `body` column** (TZ §21). Confirmation and reset messages carry a
> live token, and the log is readable by any administrator — so the text is re-rendered at send
> time and never stored. Do not "improve" this by adding the column back; a regression test fails
> if you do.

### Google Sign-In

Optional. With `GOOGLE_OAUTH_CLIENT_ID` / `GOOGLE_OAUTH_CLIENT_SECRET` unset the button is not
rendered at all and both routes return 404 — nothing breaks, and the test suite runs with no
credentials.

The flow is a plain server-side OAuth 2.0 redirect written against the standard library; **no new
package was added**, and it loads no Google JavaScript, so `deploy/nginx.conf`'s Content-Security-Policy
needs no change. It only ever signs in an **account that already exists** — it never creates one and
never assigns a role.

Set up, in order:

1. A **Google Cloud project** → *APIs & Services* → *OAuth consent screen*: External, app name,
   support email, the authorised domain (`tsul.uz`), and Privacy Policy / Terms URLs (the site has
   `/page/<slug>/` pages for these). Scopes are `openid` and `email` only — both non-sensitive, so
   **no Google verification review is required**.
2. *Credentials* → *Create OAuth client ID* → **Web application**. Authorized redirect URIs:

   | Environment | Redirect URI |
   |---|---|
   | development | `http://localhost:8350/accounts/google/callback/` |
   | production | `https://moot.tsul.uz/accounts/google/callback/` |

   Leave *Authorized JavaScript origins* empty — the flow uses none.
3. Put the client ID and secret in `.env` and restart `web`.

> **`http://192.168.100.250:8350` will always fail** with `redirect_uri_mismatch`. Google refuses a
> private IP as a redirect URI, and plain HTTP only for `localhost`/`127.0.0.1`. To try it on the
> LAN box, tunnel: `ssh -L 8350:127.0.0.1:8350 <server>` and open `http://localhost:8350/`.

The callback path deliberately sits **outside** `i18n_patterns` — Google compares `redirect_uri`
byte for byte, and a language prefix would mean registering three URIs per environment. The
person's language is carried through the flow in the session instead.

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
| `/accounts/password/reset/` | POST | 5 / hour |
| `/accounts/password/` | POST | 5 / hour |
| `/accounts/verify/` | POST | 5 / hour |
| `/team/questions/` | POST | 20 / hour |
| `/team/memorandums/` | POST | 30 / hour |
| `/team/appeals/` | POST | 10 / hour |
| `/certificates/verify/` | GET | 60 / 10 min |

The language prefix is stripped before matching, so `/ru/accounts/password/reset/` and
`/accounts/password/reset/` share one counter. Order matters: the middleware stops at the first
matching prefix, so `/accounts/password/reset/` is listed **before** `/accounts/password/` — the
other way round its own limit would never be reached.

A client that exceeds a limit gets a plain `429 Too Many Requests`. If the cache backend is
unreachable, the middleware fails open (does not block) rather than taking the site down — so this
is a best-effort throttle, not a hard guarantee, and depends on Redis being up.

> **This was broken until 2026-08-26.** The middleware compared `request.path`, which carries the
> language prefix — so `/ru/…` and `/en/…` matched nothing and **every** limit was unenforced on two
> thirds of the site's URLs. Harmless while the throttled endpoints all required a login; a
> mail-bomb amplifier the moment `/accounts/password/reset/` became anonymous and mail-sending.
> `apps.common.middleware.strip_language_prefix()` fixes it and a test covers the prefixed path.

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
