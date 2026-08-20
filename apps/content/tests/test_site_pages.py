"""Admin tahrirlaydigan sayt matni: `SitePage`, `FaqItem`, `SiteSetting`.

Uchta chegarani qulflaydi:
1. `SiteSetting` haqiqatan yagona yozuv va keshlanadi (footer har sahifada o'qiydi);
2. sayt sozlamalari faqat superadministratorda — oddiy administrator 403 oladi;
3. `0005` data migratsiyasi matnni uchala tilda bazaga ko'chirgan.
"""

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import translation

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import phone_for_role
from apps.content.context_processors import site_settings
from apps.content.models import FaqItem, SitePage, SitePageSlug, SiteSetting

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"


def make_user(role: str) -> User:
    return User.objects.create_user(phone=phone_for_role(role), password=PASSWORD, role=role)


@pytest.fixture(autouse=True)
def _clear_site_setting_cache():
    """`SiteSetting.load()` keshi testlar orasida oqib ketmasin."""
    cache.delete(SiteSetting.CACHE_KEY)
    yield
    cache.delete(SiteSetting.CACHE_KEY)


# -- SiteSetting: yagona yozuv --------------------------------------------------


def test_load_returns_the_seeded_record():
    setting = SiteSetting.load()

    assert setting.pk is not None
    assert setting.organizer_name_uz == "Toshkent davlat yuridik universiteti"
    assert setting.contact_email == "moot@tsul.uz"


def test_load_never_fails_without_a_record():
    SiteSetting.objects.all().delete()
    cache.delete(SiteSetting.CACHE_KEY)

    setting = SiteSetting.load()

    assert setting._state.adding is True
    assert setting.organizer_name == ""


def test_saving_a_second_record_updates_the_first_one():
    SiteSetting(organizer_name_uz="Ikkinchi tashkilotchi", contact_email="new@tsul.uz").save()

    assert SiteSetting.objects.count() == 1
    assert SiteSetting.objects.get().organizer_name_uz == "Ikkinchi tashkilotchi"


def test_load_is_cached_between_calls(django_assert_num_queries):
    SiteSetting.load()

    with django_assert_num_queries(0):
        SiteSetting.load()


def test_save_clears_the_cache():
    SiteSetting.load()

    setting = SiteSetting.objects.get()
    setting.organizer_name_uz = "Yangi nom"
    setting.save()

    assert SiteSetting.load().organizer_name_uz == "Yangi nom"


def test_context_processor_exposes_the_settings(rf):
    context = site_settings(rf.get("/"))

    assert context["site_settings"].contact_email == "moot@tsul.uz"


# -- TranslatedText fallback ----------------------------------------------------


def test_translated_text_falls_back_to_uzbek_on_site_page():
    page = SitePage.objects.get(slug=SitePageSlug.ABOUT)
    page.title_ru = ""
    page.save()

    with translation.override("ru"):
        assert page.title == page.title_uz


def test_translated_text_returns_the_active_language():
    page = SitePage.objects.get(slug=SitePageSlug.ABOUT)

    with translation.override("ru"):
        assert page.title == "О конкурсе"


def test_translated_text_on_faq_and_settings():
    item = FaqItem.objects.create(
        question_uz="Savol", answer_uz="Javob", question_en="Question", answer_en="Answer"
    )

    with translation.override("en"):
        assert item.question == "Question"
    with translation.override("ru"):
        assert item.answer == "Javob"  # ruscha yo'q → o'zbekchaga tushadi
        assert SiteSetting.load().address == (
            "Ташкентский государственный юридический университет, Ташкент, Узбекистан"
        )


# -- Ruxsatlar ------------------------------------------------------------------


@pytest.mark.parametrize("url_name", ["content_mgmt:pages_list", "content_mgmt:faq_list"])
@pytest.mark.parametrize("role", [Roles.TEAM, Roles.JUDGE])
def test_participants_cannot_open_content_lists(client, url_name, role):
    client.force_login(make_user(role))

    assert client.get(reverse(url_name)).status_code == 403


@pytest.mark.parametrize("url_name", ["content_mgmt:pages_list", "content_mgmt:faq_list"])
@pytest.mark.parametrize("role", [Roles.ADMIN, Roles.SUPERADMIN])
def test_management_staff_can_open_content_lists(client, url_name, role):
    client.force_login(make_user(role))

    assert client.get(reverse(url_name)).status_code == 200


def test_site_settings_are_forbidden_for_a_plain_administrator(client):
    """Eng muhim chegara: sayt identifikatsiyasi administrator qo'lida emas."""
    client.force_login(make_user(Roles.ADMIN))

    assert client.get(reverse("content_mgmt:site_settings")).status_code == 403


def test_site_settings_are_open_for_a_superadministrator(client):
    client.force_login(make_user(Roles.SUPERADMIN))

    assert client.get(reverse("content_mgmt:site_settings")).status_code == 200


def test_site_settings_post_is_also_blocked_for_an_administrator(client):
    """Tugmani yashirish himoya emas — POST ham serverda to'siladi."""
    client.force_login(make_user(Roles.ADMIN))

    response = client.post(reverse("content_mgmt:site_settings"), {"organizer_name_uz": "Buzilgan"})

    assert response.status_code == 403
    assert SiteSetting.objects.get().organizer_name_uz == "Toshkent davlat yuridik universiteti"


def test_unknown_page_slug_is_404(client):
    client.force_login(make_user(Roles.ADMIN))

    assert client.get(reverse("content_mgmt:page_edit", args=["invented"])).status_code == 404


# -- Til tablari ----------------------------------------------------------------


def _panel_markup(html: str, code: str) -> str:
    """`<div … id="lang-panel-XX"` ochilish tegi."""
    return "<div" + html.split(f'id="lang-panel-{code}"')[0].rsplit("<div", 1)[1]


def test_lang_query_opens_the_matching_tab(client):
    client.force_login(make_user(Roles.ADMIN))

    response = client.get(reverse("content_mgmt:page_edit", args=["about"]), {"lang": "ru"})
    html = response.content.decode()

    assert response.context["active_lang"] == "ru"
    assert 'id="lang-tab-ru"' in html
    assert 'aria-controls="lang-panel-ru"\n                aria-selected="true"' in html
    # Faol panel `hidden` sinfisiz chiziladi — JS ishlamasa ham ko'rinadi.
    assert "hidden" not in _panel_markup(html, "ru")
    assert "hidden" in _panel_markup(html, "uz")


@pytest.mark.parametrize("requested", ["", "de", "zz", "ru-RU"])
def test_unknown_language_falls_back_to_uzbek(client, requested):
    client.force_login(make_user(Roles.ADMIN))

    response = client.get(
        reverse("content_mgmt:page_edit", args=["about"]), {"lang": requested} if requested else {}
    )

    expected = "ru" if requested == "ru-RU" else "uz"
    assert response.context["active_lang"] == expected


def test_form_groups_fields_by_language(client):
    client.force_login(make_user(Roles.ADMIN))

    form = client.get(reverse("content_mgmt:page_edit", args=["about"])).context["form"]

    assert [field.name for field in form.common_fields] == ["is_published"]
    tabs = {tab["code"]: tab for tab in form.language_tabs}
    assert list(tabs) == ["uz", "ru", "en"]
    assert [field.name for field in tabs["ru"]["fields"]] == ["title_ru", "body_ru"]
    assert tabs["uz"]["is_required"] is True
    assert tabs["en"]["is_required"] is False
    assert tabs["en"]["is_filled"] is True


def test_empty_language_tab_is_marked_unfilled(client):
    SitePage.objects.filter(slug="about").update(title_en="", body_en="")
    client.force_login(make_user(Roles.ADMIN))

    form = client.get(reverse("content_mgmt:page_edit", args=["about"])).context["form"]
    tabs = {tab["code"]: tab for tab in form.language_tabs}

    assert tabs["en"]["is_filled"] is False


def test_failed_save_opens_the_tab_holding_the_error(client):
    """Xato boshqa tilda bo'lsa, forma o'sha tabda ochilishi kerak — aks holda
    administrator "saqlanmadi" xabarini ko'radi, sababini esa ko'rmaydi."""
    client.force_login(make_user(Roles.ADMIN))

    response = client.post(
        reverse("content_mgmt:faq_create"),
        {
            "display_order": 120,
            "is_active": "on",
            "question_uz": "Savol",
            "answer_uz": "Javob",
            "question_ru": "x" * 501,  # max_length=500
            "answer_ru": "",
            "question_en": "",
            "answer_en": "",
        },
    )

    assert response.status_code == 200
    assert response.context["active_lang"] == "ru"
    assert response.context["form"].language_tabs[1]["has_errors"] is True


# -- Saqlash va audit -----------------------------------------------------------


def test_saving_a_page_writes_an_audit_record(client):
    admin = make_user(Roles.ADMIN)
    client.force_login(admin)
    page = SitePage.objects.get(slug="about")

    response = client.post(
        reverse("content_mgmt:page_edit", args=["about"]),
        {
            "is_published": "on",
            "title_uz": "Tanlov haqida (yangilangan)",
            "title_ru": page.title_ru,
            "title_en": page.title_en,
            "body_uz": page.body_uz,
            "body_ru": page.body_ru,
            "body_en": page.body_en,
        },
    )

    assert response.status_code == 302
    page.refresh_from_db()
    assert page.title_uz == "Tanlov haqida (yangilangan)"
    assert page.updated_by == admin

    log = AuditLog.objects.get(action="content.page.update")
    assert log.actor == admin
    assert log.object_id == str(page.pk)
    assert log.after_data["title_uz"] == "Tanlov haqida (yangilangan)"
    assert log.before_data["title_uz"] == "Tanlov haqida"


def test_faq_create_update_and_delete_are_audited(client):
    admin = make_user(Roles.ADMIN)
    client.force_login(admin)

    created = client.post(
        reverse("content_mgmt:faq_create"),
        {
            "display_order": 110,
            "is_active": "on",
            "question_uz": "Yangi savol",
            "answer_uz": "Yangi javob",
            "question_ru": "",
            "answer_ru": "",
            "question_en": "",
            "answer_en": "",
        },
    )
    assert created.status_code == 302
    item = FaqItem.objects.get(display_order=110)

    client.post(
        reverse("content_mgmt:faq_edit", args=[item.pk]),
        {
            "display_order": 110,
            "is_active": "on",
            "question_uz": "Tuzatilgan savol",
            "answer_uz": "Yangi javob",
            "question_ru": "",
            "answer_ru": "",
            "question_en": "",
            "answer_en": "",
        },
    )
    client.post(reverse("content_mgmt:faq_delete", args=[item.pk]))

    assert not FaqItem.objects.filter(pk=item.pk).exists()
    assert set(AuditLog.objects.values_list("action", flat=True)) == {
        "content.faq.create",
        "content.faq.update",
        "content.faq.delete",
    }
    deleted = AuditLog.objects.get(action="content.faq.delete")
    assert deleted.object_type == "FaqItem"
    assert deleted.object_id == str(item.pk)


def test_superadmin_saves_site_settings_and_it_is_audited(client):
    superadmin = make_user(Roles.SUPERADMIN)
    client.force_login(superadmin)
    setting = SiteSetting.objects.get()

    response = client.post(
        reverse("content_mgmt:site_settings"),
        {
            "organizer_name_uz": setting.organizer_name_uz,
            "organizer_name_ru": setting.organizer_name_ru,
            "organizer_name_en": setting.organizer_name_en,
            "address_uz": setting.address_uz,
            "address_ru": setting.address_ru,
            "address_en": setting.address_en,
            "contact_email": "moot@tsul.uz",
            "contact_phone": "+998 71 233 66 36",
            "telegram_url": "",
            "facebook_url": "",
            "instagram_url": "",
            "youtube_url": "",
        },
    )

    assert response.status_code == 302
    assert SiteSetting.objects.count() == 1
    assert SiteSetting.load().contact_phone == "+998 71 233 66 36"

    log = AuditLog.objects.get(action="content.settings.update")
    assert log.actor == superadmin
    assert log.after_data == {"contact_phone": "+998 71 233 66 36"}


def test_page_form_opens_when_the_row_was_never_created(client):
    """Ro'yxat `SitePageSlug` dan quriladi — yozuvi yo'q sahifa ham ochilishi kerak."""
    SitePage.objects.filter(slug="faq").delete()
    client.force_login(make_user(Roles.ADMIN))

    assert client.get(reverse("content_mgmt:pages_list")).status_code == 200
    assert client.get(reverse("content_mgmt:page_edit", args=["faq"])).status_code == 200


def test_page_row_is_created_on_first_save_when_missing(client):
    SitePage.objects.filter(slug="faq").delete()
    client.force_login(make_user(Roles.ADMIN))

    response = client.post(
        reverse("content_mgmt:page_edit", args=["faq"]),
        {"is_published": "on", "title_uz": "Savol-javob", "body_uz": "Matn"},
    )

    assert response.status_code == 302
    assert SitePage.objects.get(slug="faq").title_uz == "Savol-javob"


# -- Data migratsiyasi natijasi -------------------------------------------------


def test_migration_seeded_every_fixed_page():
    assert SitePage.objects.count() == 4
    assert set(SitePage.objects.values_list("slug", flat=True)) == set(SitePageSlug.values)


def test_migration_seeded_ten_faq_items():
    assert FaqItem.objects.count() == 10
    assert FaqItem.objects.filter(is_active=True).count() == 10
    assert list(FaqItem.objects.values_list("display_order", flat=True)) == list(range(10, 101, 10))


def test_seeded_about_page_is_complete_in_all_three_languages():
    page = SitePage.objects.get(slug=SitePageSlug.ABOUT)

    for code in ("uz", "ru", "en"):
        assert getattr(page, f"title_{code}"), code
        assert getattr(page, f"body_{code}"), code
    # HTML markdown ga o'girilgan, teg qolmagan.
    assert "<strong>" not in page.body_uz
    assert "**International Digital Law Moot**" in page.body_uz
    assert "](/ru/rules/)" in page.body_ru


def test_seeded_faq_answers_are_translated():
    item = FaqItem.objects.order_by("display_order").first()

    assert item.question_uz and item.question_ru and item.question_en
    assert item.answer_uz and item.answer_ru and item.answer_en
