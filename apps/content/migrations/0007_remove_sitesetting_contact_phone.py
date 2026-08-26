"""`SiteSetting.contact_phone` ni olib tashlash.

Loyihada telefon umuman qolmaydi: identifikator ham, aloqa rekviziti ham
email (TZ §12.4). Tashkilotning ochiq aloqa manzili `contact_email` da
qoladi va u endi qoidadan istisno emas.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("content", "0006_alter_faqitem_display_order_alter_faqitem_is_active_and_more"),
    ]

    operations = [
        migrations.RemoveField(model_name="sitesetting", name="contact_phone"),
    ]
