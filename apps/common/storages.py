from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateFileStorage(FileSystemStorage):
    """Maxfiy fayllar uchun storage — web server orqali TO'G'RIDAN-TO'G'RI ochilmaydi.

    TZ §10.20, §18.4: maxfiy fayllar hech qachon ochiq /media/ URL orqali berilmaydi.
    Fayllar faqat permission tekshiruvchi download view orqali uzatiladi.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("location", settings.PRIVATE_MEDIA_ROOT)
        kwargs.setdefault("base_url", None)
        super().__init__(**kwargs)

    def url(self, name):
        raise NotImplementedError(
            "Private files have no public URL — serve via a permission-checked view."
        )


private_storage = PrivateFileStorage()
