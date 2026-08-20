"""Certificate.recipient_email ni o'chirish.

Email loyihadan butunlay olib tashlandi: sertifikat qabul qiluvchisi
`recipient_reference` (TeamMember/Judge/Coach ID) orqali aniqlanadi va
faqat kabinet orqali beriladi.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("certificates", "0002_alter_certificate_recipient_reference"),
    ]

    operations = [
        migrations.RemoveField(model_name="certificate", name="recipient_email"),
    ]
