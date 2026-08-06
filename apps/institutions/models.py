from django.db import models

from apps.common.models import BaseModel


def normalize_institution_name(name: str) -> str:
    """OTM nomini takror yozuvlarni aniqlash uchun normallashtiradi (TZ §12.3)."""
    return " ".join(name.lower().replace("’", "'").split())


class Institution(BaseModel):
    name = models.CharField(max_length=255)
    country = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    website = models.URLField(blank=True)
    normalized_name = models.CharField(max_length=255, db_index=True, editable=False)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs) -> None:
        self.normalized_name = normalize_institution_name(self.name)
        super().save(*args, **kwargs)

    @classmethod
    def get_or_create_by_name(cls, name: str, country: str = "", city: str = "") -> "Institution":
        normalized = normalize_institution_name(name)
        existing = cls.objects.filter(normalized_name=normalized).first()
        if existing:
            return existing
        return cls.objects.create(name=name.strip(), country=country, city=city)
