"""Administrator-facing account forms (TZ FR-AUTH-002, 003, 005).

`apps/accounts/forms.py` holds the public sign-in flow; this module is only
for the management panel.

The administrator-driven password reset stays even though the self-service one
exists now. It is the only way back when the mailbox itself is dead or was
mistyped at sign-up — a failure mode that arrived WITH email and that the
phone identifier never had. The temporary password is shown once on screen and
is never put into a mail.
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


class AdminReasonForm(forms.Form):
    """Base for every administrator action that must justify itself.

    The reason is mandatory (FR-AUD-002): an audit row without one answers
    "who and when" but never "why", which is the only question anybody
    actually asks months later. Declaring the field once means a new
    administrator action cannot quietly ship without it.
    """

    reason = forms.CharField(
        label=_("Reason"),
        widget=forms.Textarea(attrs={"rows": 3, "class": TEXTAREA_CLASSES}),
        help_text=_("Recorded in the audit log (FR-AUD-002)."),
    )


class AdminPasswordResetForm(AdminReasonForm):
    """Administrator parolni tiklashi (TZ FR-AUTH-003 o'rniga).

    `new_password` bo'sh qoldirilsa xavfsiz vaqtinchalik parol generatsiya
    qilinadi. Parol HECH QAYERGA saqlanmaydi va logga yozilmaydi (TZ §21) —
    faqat javob sahifasida BIR MARTA ko'rsatiladi.
    """

    # Inherited fields come first by default, so the order is restated here:
    # the password box belongs above the reason, where it was.
    field_order = ["new_password", "reason"]

    new_password = forms.CharField(
        label=_("New password"),
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "class": INPUT_CLASSES}),
        help_text=_("Leave empty to generate a strong temporary password."),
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


class UserActiveToggleForm(AdminReasonForm):
    """FR-AUTH-005: hisobni vaqtincha bloklash / blokdan chiqarish."""


class UserVerifyEmailForm(AdminReasonForm):
    """FR-AUTH-002: administrator manzilni "tasdiqlangan" deb belgilaydi.

    Faqat BIR TOMONLAMA — "tasdiqni bekor qilish" tugmasi ataylab yo'q. U
    bo'lsa, administrator ariza topshirishni to'sib qo'ya olardi va bu
    bloklashdan farqli o'laroq hech qanday tushunarli iz qoldirmasdi:
    foydalanuvchi kabinetga kiradi, hammasi joyida ko'rinadi, lekin
    "Yuborish" ishlamaydi.

    Bu yo'l pochta qutisi o'lgan yoki universitet relayi xatni yutib yuborgan
    holat uchun kerak — ya'ni aynan email joriy qilgan nosozlik turi uchun.
    """
