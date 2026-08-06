from .base import *

DEBUG = True

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["*"])

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

# Lokal/test: ClamAV konteynerисиz ishlash uchun skan o'tkazib yuboriladi
CLAMAV_FAIL_OPEN = True
