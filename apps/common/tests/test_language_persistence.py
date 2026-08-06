"""Tanlangan til prefikssiz manzillarda ham saqlanishi (regressiya).

Muammo: `i18n_patterns(prefix_default_language=False)` bilan Django prefikssiz
manzilni har doim asosiy til deb hisoblaydi va til cookie'siga qaramaydi.
Shu sababli "ru" tanlagan foydalanuvchi logotipni bosishi yoki tizimga
kirgandan keyin `/` ga tushishi bilan yana asosiy tilga qaytardi.
`PreferredLanguageRedirectMiddleware` buni tuzatadi.

Test sozlamalarida LANGUAGE_CODE = "en" (config/settings/test.py).
"""

import pytest
from django.conf import settings
from django.urls import reverse

COOKIE = settings.LANGUAGE_COOKIE_NAME


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/", "/case/", "/news/", "/results/"])
def test_non_default_language_cookie_redirects_to_prefixed_url(client, path):
    client.cookies[COOKIE] = "ru"
    response = client.get(path)
    assert response.status_code == 302
    assert response["Location"] == f"/ru{path}"


@pytest.mark.django_db
def test_default_language_cookie_keeps_clean_urls(client):
    """uz/en (asosiy til) uchun manzil prefikssiz qoladi — qo'shimcha redirect yo'q."""
    client.cookies[COOKIE] = settings.LANGUAGE_CODE
    assert client.get("/case/").status_code == 200


@pytest.mark.django_db
def test_no_cookie_serves_default_language_directly(client):
    assert client.get("/case/").status_code == 200


@pytest.mark.django_db
def test_already_prefixed_url_is_not_redirected_again(client):
    """Redirect halqasi bo'lmasligi kerak."""
    client.cookies[COOKIE] = "ru"
    assert client.get("/ru/case/").status_code == 200


@pytest.mark.django_db
def test_post_is_never_redirected(client):
    """POST'ni yo'naltirish forma ma'lumotini yo'qotardi."""
    client.cookies[COOKIE] = "ru"
    response = client.post(reverse("set_language"), {"language": "ru", "next": "/"})
    assert response.status_code == 302
    assert response["Location"].endswith("/ru/")


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/healthz/", "/static/css/app.css", "/media/uploads/x.pdf"])
def test_paths_outside_i18n_patterns_are_untouched(client, path):
    """Til prefiksi qo'shilsa bu manzillar 404 bo'lardi."""
    client.cookies[COOKIE] = "ru"
    response = client.get(path)
    assert response.status_code != 302 or "/ru/" not in response.get("Location", "")


@pytest.mark.django_db
def test_unknown_cookie_value_is_ignored(client):
    client.cookies[COOKIE] = "klingon"
    assert client.get("/case/").status_code == 200


@pytest.mark.django_db
def test_switching_language_then_visiting_root_stays_switched(client):
    """To'liq foydalanuvchi oqimi: til almashtirildi → bosh sahifaga qaytildi."""
    client.post(reverse("set_language"), {"language": "ru", "next": "/"})
    response = client.get("/", follow=True)
    assert response.redirect_chain[-1][0] == "/ru/"
    assert response.status_code == 200


@pytest.mark.django_db
def test_switching_back_to_default_language_leaves_the_prefixed_url(client):
    """Regressiya: prefiksli sahifadan asosiy tilga qaytish.

    `set_language` i18n_patterns ichida bo'lmasa, `/ru/...` manzilidan asosiy
    tilga o'tishda `translate_url` manzilni tanimay, foydalanuvchi eski tildagi
    `/ru/...` sahifasida qolib ketardi.
    """
    switch_url = f"/ru{reverse('set_language')}"
    response = client.post(switch_url, {"language": settings.LANGUAGE_CODE, "next": "/ru/case/"})
    assert response.status_code == 302
    assert response["Location"] == "/case/"


@pytest.mark.django_db
def test_switching_between_two_non_default_languages(client):
    """ru → uz: ikkalasi ham prefiksli (test sozlamalarida asosiy til — en)."""
    switch_url = f"/ru{reverse('set_language')}"
    response = client.post(switch_url, {"language": "uz", "next": "/ru/news/"})
    assert response.status_code == 302
    assert response["Location"] == "/uz/news/"


@pytest.mark.django_db
def test_set_language_is_reachable_with_and_without_prefix(client):
    """Ikkala shakl ham ishlashi kerak — shablon faol tilga qarab birini chiqaradi."""
    for url in (reverse("set_language"), f"/ru{reverse('set_language')}"):
        assert client.post(url, {"language": "ru", "next": "/"}).status_code == 302
