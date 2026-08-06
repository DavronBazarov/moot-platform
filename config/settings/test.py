from .base import *

DEBUG = False

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

AXES_ENABLED = False

# Testlar manba matnlar (ingliz tili) bo'yicha assert qiladi — tarjima aralashmasin
LANGUAGE_CODE = "en"

# Lokal/test: ClamAV konteynerисиz ishlash uchun skan o'tkazib yuboriladi
CLAMAV_FAIL_OPEN = True
