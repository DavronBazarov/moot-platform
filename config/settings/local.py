from .base import *

DEBUG = True

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["*"])

# Lokal/test: ClamAV konteynerисиz ishlash uchun skan o'tkazib yuboriladi
CLAMAV_FAIL_OPEN = True

# Dev: barcha xatlar mailpit'ga tushadi va tashqariga CHIQMAYDI.
# Ko'rish: http://127.0.0.1:8025
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
