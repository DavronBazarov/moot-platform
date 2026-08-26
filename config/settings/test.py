from .base import *

DEBUG = False

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

AXES_ENABLED = False

# Testlar manba matnlar (ingliz tili) bo'yicha assert qiladi — tarjima aralashmasin
LANGUAGE_CODE = "en"

# Lokal/test: ClamAV konteynerисиz ishlash uchun skan o'tkazib yuboriladi
CLAMAV_FAIL_OPEN = True

# `django.core.mail.outbox` faqat shu backend bilan to'ladi.
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Xatdagi havolalar testda barqaror bo'lsin.
SITE_BASE_URL = "http://testserver"
