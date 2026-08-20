"""Administrator-facing account forms (TZ FR-AUTH-003 dan chetlashish).

YANGI FAYL. `apps/accounts/forms.py` (kirish va ro'yxatdan o'tish formalari)
boshqa vazifaning egaligida — bu modul faqat boshqaruv paneli uchun.

Email loyihadan olib tashlangach parolni "o'zim tiklayman" oqimi (tokenli xat)
yo'q. O'rniga administrator yangi parol beradi va uni foydalanuvchiga telefon
orqali aytadi (SMS ham yo'q — TZ §11).
"""

from __future__ import annotations

import secrets

from django import forms
from django.contrib.auth import password_validation
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.common.form_styles import INPUT_CLASSES, TEXTAREA_CLASSES

# 14 belgi barcha faol validatorlardan o'tadi (MinimumLengthValidator(10),
# CommonPasswordValidator, NumericPasswordValidator, UserAttributeSimilarity).
TEMP_PASSWORD_LENGTH = 14

# Chalkashtiruvchi belgilar (0/O, 1/l/I) ataylab yo'q — parol telefonda
# og'zaki aytiladi, "nol"ni "O" deb yozib olish eng ko'p uchraydigan xato.
UNAMBIGUOUS_ALPHABET = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_temp_password(length: int = TEMP_PASSWORD_LENGTH) -> str:
    """Kriptografik jihatdan xavfsiz vaqtinchalik parol."""
    return "".join(secrets.choice(UNAMBIGUOUS_ALPHABET) for _ in range(length))


class AdminPasswordResetForm(forms.Form):
    """Administrator parolni tiklashi (TZ FR-AUTH-003 o'rniga).

    `new_password` bo'sh qoldirilsa xavfsiz vaqtinchalik parol generatsiya
    qilinadi. Parol HECH QAYERGA saqlanmaydi va logga yozilmaydi (TZ §21) —
    faqat javob sahifasida BIR MARTA ko'rsatiladi.
    """

    new_password = forms.CharField(
        label=_("New password"),
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "class": INPUT_CLASSES}),
        help_text=_("Leave empty to generate a strong temporary password."),
    )
    reason = forms.CharField(
        label=_("Reason"),
        widget=forms.Textarea(attrs={"rows": 3, "class": TEXTAREA_CLASSES}),
        help_text=_("Recorded in the audit log (FR-AUD-002)."),
    )

    def __init__(self, *args, target: User, **kwargs) -> None:
        # Parol validatorlari foydalanuvchi atributlari bilan solishtiradi
        # (`UserAttributeSimilarityValidator`), shuning uchun nishon majburiy.
        self.target = target
        super().__init__(*args, **kwargs)

    def clean_new_password(self) -> str:
        password = self.cleaned_data.get("new_password", "")
        if password:
            password_validation.validate_password(password, self.target)
        return password


class UserActiveToggleForm(forms.Form):
    """FR-AUTH-005: hisobni vaqtincha bloklash / blokdan chiqarish.

    Sabab majburiy — audit yozuvi sababsiz qolsa, keyinchalik "nega bloklangan"
    degan savolga javob beradigan manba qolmaydi (FR-AUD-002).
    """

    reason = forms.CharField(
        label=_("Reason"),
        widget=forms.Textarea(attrs={"rows": 3, "class": TEXTAREA_CLASSES}),
        help_text=_("Recorded in the audit log (FR-AUD-002)."),
    )
