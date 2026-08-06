"""makemigrations — tarjimalar o'chirilgan holda ishlaydi.

Sabab: model `verbose_name` / `choices` matnlari `gettext_lazy` bilan o'ralgan.
Migratsiya serializatori lazy matnni `str()` qiladi, ya'ni faol tilga qarab
turlicha qiymat yozadi. Natijada tarjimalar to'ldirilgach `makemigrations --check`
har safar "o'zgarish bor" deb hisoblab, bo'sh migratsiyalar talab qilardi.
`deactivate_all()` msgid (ingliz manba matni) qaytarishni kafolatlaydi.
"""

from django.core.management.commands.makemigrations import Command as MakeMigrationsCommand
from django.utils import translation


class Command(MakeMigrationsCommand):
    def handle(self, *app_labels, **options):
        translation.deactivate_all()
        return super().handle(*app_labels, **options)
