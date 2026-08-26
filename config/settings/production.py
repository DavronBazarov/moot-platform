from .base import *

DEBUG = False

SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_PRELOAD = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SESSION_COOKIE_AGE = 60 * 60 * 12  # 12 soat

# Nginx X-Real-IP ni $remote_addr bilan QAYTA yozadi (spoof qilib bo'lmaydi),
# shuning uchun audit va axes uchun ishonchli manba (§18.7, FR-AUD-001).
# `proxy_count` MUHIM: X-Real-IP har doim BITTA manzil saqlaydi, ipware esa
# `proxy_count=1` da sarlavhada ikkita manzil (mijoz + proxy) bo'lishini kutadi.
# Natijada `get_client_ip()` har doim None qaytarardi va AccessLog yozuvlari
# `ip_address=None` bilan tushardi — ya'ni IP bo'yicha bloklash ishlamas,
# audit jurnalida esa manzil bo'lmas edi (FR-AUD-001 buziladi).
# Bitta manzilli sarlavha uchun to'g'ri qiymat — None.
AXES_IPWARE_META_PRECEDENCE_ORDER = ("HTTP_X_REAL_IP",)
AXES_IPWARE_PROXY_COUNT = None

# ClamAV production'da MAJBURIY — yoqilmasa fayl skanlanmaydi va faol bo'lmaydi
CLAMAV_ENABLED = env.bool("CLAMAV_ENABLED", default=True)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Production: haqiqiy SMTP relay. TLS standart holda YOQIQ — sozlama
# unutilsa xat ochiq kanalda ketib qolmasligi kerak.
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
