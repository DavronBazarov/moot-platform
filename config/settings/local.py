from .base import *

DEBUG = True

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["*"])

# Lokal/test: ClamAV konteynerисиz ishlash uchun skan o'tkazib yuboriladi
CLAMAV_FAIL_OPEN = True
