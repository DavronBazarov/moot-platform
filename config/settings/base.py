from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = ["axes"]

LOCAL_APPS = [
    "apps.common",
    "apps.accounts",
    "apps.audit",
    "apps.competitions",
    "apps.institutions",
    "apps.teams",
    "apps.judges",
    "apps.content",
    "apps.cases",
    "apps.memorandums",
    "apps.written_evaluations",
    "apps.oral_rounds",
    "apps.appeals",
    "apps.results",
    "apps.certificates",
    "apps.notifications",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    # Tanlangan tilni prefikssiz manzillarda ham saqlaydi (LocaleMiddleware'dan keyin)
    "apps.common.middleware.PreferredLanguageRedirectMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.common.middleware.RateLimitMiddleware",
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# FR-AUTH-006: ko'p noto'g'ri urinishda vaqtinchalik cheklash
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 0.25  # soat — 15 daqiqa
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
# Manzilni registrni o'zgartirib yozish mumkin — normallashtirmasa bloklashni
# chetlab o'tish mumkin (apps/accounts/auth_hooks.py dagi izohga qarang).
AXES_USERNAME_CALLABLE = "apps.accounts.auth_hooks.axes_username"

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "apps.notifications.context_processors.notifications",
                "apps.content.context_processors.site_settings",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        # Ro'yxat ATAYLAB aniq yozilgan: standart qiymatda `username` bor,
        # modelda esa bunday maydon yo'q va `getattr` uni jimgina o'tkazib
        # yuboradi. Validator har atributni `\W+` bo'yicha bo'ladi, ya'ni
        # `alice@tsul.uz` `alice`, `tsul` va `uz` ga o'xshash parollarni ham
        # to'sadi.
        "OPTIONS": {"user_attributes": ("email", "first_name", "last_name")},
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Ko'p tillilik: asosiy til — o'zbekcha; manba matnlar (msgid) ingliz tilida
LANGUAGE_CODE = "uz"
LANGUAGES = [
    ("uz", "O‘zbekcha"),
    ("ru", "Русский"),
    ("en", "English"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]
LANGUAGE_COOKIE_NAME = "moot_language"
LANGUAGE_COOKIE_SAMESITE = "Lax"

TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Maxfiy fayllar (memorandum, hujjatlar) — web server orqali ochilmaydigan katalog
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "accounts:login"
# Manzil emas, URL nomi: so'rov paytida faol tilga mos prefiks bilan hisoblanadi
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# Ham parol tiklash, ham email tasdiqlash havolasi shu muddat bilan yashaydi:
# `PasswordResetTokenGenerator.check_token` bu sozlamani TO'G'RIDAN o'qiydi,
# ya'ni har havolaga alohida muddat qo'yish Django'ning o'z tekshiruvini qayta
# yozishni talab qilardi. Muddati o'tgani muammo emas — "havolani qayta
# yuborish" tugmasi bor.
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 3  # 3 kun

# ── Chiquvchi pochta (TZ §31, FR-NOT-001) ────────────────────────────────────
# `EMAIL_BACKEND` bu yerda ATAYIN yo'q — u har muhitda alohida e'lon qilinadi,
# aks holda noto'g'ri muhitda jimgina haqiqiy SMTP'ga urinib ketilardi.
EMAIL_HOST = env("EMAIL_HOST", default="mailpit")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
# Worker SMTP javobini kutib osilib qolmasin.
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@moot.tsul.uz")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# Xatdagi havolalar MUTLAQ bo'lishi kerak, servis qatlamida esa `request` yo'q.
# `django.contrib.sites` o'rnatilmagan — bitta sozlama yetarli.
SITE_BASE_URL = env("SITE_BASE_URL", default="http://localhost:8350").rstrip("/")

# Jurnal cheksiz o'smasin (`apps.notifications.tasks.purge_email_logs`).
EMAIL_LOG_RETENTION_DAYS = env.int("EMAIL_LOG_RETENTION_DAYS", default=180)

# ── Google orqali kirish (TZ da yo'q — `docs/tz-chetlashish.md` §4) ──────────
# Bo'sh bo'lsa tugma UMUMAN render qilinmaydi va manzillar 404 beradi, ya'ni
# testlar ham, rekvizitsiz muhit ham hech qanday xatosiz ishlaydi.
GOOGLE_OAUTH_CLIENT_ID = env("GOOGLE_OAUTH_CLIENT_ID", default="")
GOOGLE_OAUTH_CLIENT_SECRET = env("GOOGLE_OAUTH_CLIENT_SECRET", default="")

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

CLAMAV_ENABLED = env.bool("CLAMAV_ENABLED", default=False)
# Skaner o'chiq bo'lsa fayl "clean" deb hisoblansinmi? Faqat dev/test uchun True.
CLAMAV_FAIL_OPEN = False
CLAMAV_HOST = env("CLAMAV_HOST", default="clamav")
CLAMAV_PORT = env.int("CLAMAV_PORT", default=3310)

REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")

CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TIMEZONE = TIME_ZONE

# TZ §22: rejalashtirilgan fon vazifalari (Celery Beat)
CELERY_BEAT_SCHEDULE = {
    "publish-scheduled-news": {
        "task": "apps.content.tasks.publish_scheduled_news",
        "schedule": 300.0,  # har 5 daqiqada
    },
    "remind-written-deadlines": {
        "task": "apps.written_evaluations.tasks.remind_written_deadlines",
        "schedule": 60.0 * 60 * 6,  # har 6 soatda
    },
    # Broker yotganda `queue_email` jimgina o'tib ketadi va qator `queued`
    # bo'lib qoladi — hech kim uni olmaydi. Shularni qaytadan navbatga qo'yadi.
    "requeue-stale-emails": {
        "task": "apps.notifications.tasks.requeue_stale_emails",
        "schedule": 60.0 * 30,  # har 30 daqiqada
    },
    # TZ §21 monitoring bandi 9 — "Email yuborish xatolari".
    "alert-failed-emails": {
        "task": "apps.notifications.tasks.alert_failed_emails",
        "schedule": 60.0 * 60,  # soatiga bir marta
    },
    "purge-email-logs": {
        "task": "apps.notifications.tasks.purge_email_logs",
        "schedule": 60.0 * 60 * 24,  # kuniga bir marta
    },
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# TZ §21: loglar — parol/token/maxfiy matn hech qachon logga yozilmaydi
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {"level": "WARNING"},
        "django.security": {"level": "WARNING"},
    },
}
