"""`User` menejeri — hisob yaratishning yagona nuqtasi.

DIQQAT: klass nomi ham, modul yo'li ham O'ZGARMAYDI. `use_in_migrations = True`
sabab `apps/accounts/migrations/0001_initial.py` da `apps.accounts.managers.
UserManager()` yo'li muzlatilgan — nomini o'zgartirish o'sha migratsiyani
import xatosi bilan buzadi.
"""

from django.contrib.auth.base_user import BaseUserManager

from apps.common.phone import normalize_uz_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone, password, **extra_fields):
        if not phone:
            raise ValueError("Phone is required")
        # Normalizatsiya AYNAN shu yerda: bazada bitta ko'rinish bo'lmasa
        # kirish jimgina uzilib qoladi (foydalanuvchi boshqa formatda yozadi).
        phone = normalize_uz_phone(phone)
        user = self.model(phone=phone, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(phone, password, **extra_fields)

    def create_superuser(self, phone, password=None, **extra_fields):
        from apps.accounts.models import Roles

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", Roles.SUPERADMIN)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")
        return self._create_user(phone, password, **extra_fields)
