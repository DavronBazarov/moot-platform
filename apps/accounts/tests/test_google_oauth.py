"""Google orqali kirish (TZ da yo'q — `docs/tz-chetlashish.md` §4).

Tarmoqqa chiqilmaydi: `apps.accounts.oauth` da ikkita seam bor
(`exchange_code`, `fetch_userinfo`) va ular monkeypatch qilinadi. `state`
esa haqiqiy — u start view orqali sessiyaga yoziladi, ya'ni test oqimning
CSRF himoyasini ham birga tekshiradi.
"""

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from apps.accounts import oauth, services
from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _fresh_rate_limit():
    """`/accounts/google/start/` soatiga 10 marta cheklangan.

    `LocMemCache` bitta jarayonda butun to'plam bo'ylab yashaydi va testlar
    tasodifiy tartibda ketadi, ya'ni hisoblagich modullar orasida oqib
    o'tardi: o'ninchi testdan keyin start view 429 qaytarib, sessiyaga hech
    narsa yozmasdi.
    """
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


FAKE_ACCESS_TOKEN = "ya29.FAKE-ACCESS-TOKEN"  # noqa: S105 — soxta qiymat
FAKE_CLIENT_SECRET = "test-client-secret"  # noqa: S105
SUB = "112233445566778899"

START = "google_oauth:start"
CALLBACK = "google_oauth:callback"


@pytest.fixture
def google(monkeypatch, settings):
    """Rekvizitlarni yoqadi va Google javoblarini almashtiradi."""
    settings.GOOGLE_OAUTH_CLIENT_ID = "cid.apps.googleusercontent.com"
    settings.GOOGLE_OAUTH_CLIENT_SECRET = FAKE_CLIENT_SECRET

    def _configure(email="rep5000001@example.test", verified=True, sub=SUB):
        monkeypatch.setattr(
            oauth,
            "exchange_code",
            lambda code, redirect_uri: {"access_token": FAKE_ACCESS_TOKEN},
        )
        monkeypatch.setattr(
            oauth,
            "fetch_userinfo",
            lambda token: {"sub": sub, "email": email, "email_verified": verified},
        )

    return _configure


def start(client):
    """Haqiqiy `state` bilan boshlaydi va (state, redirect) qaytaradi."""
    response = client.post(reverse(START))
    return client.session["google_oauth"]["state"], response["Location"]


def callback(client, state, **extra):
    return client.get(reverse(CALLBACK), {"state": state, "code": "auth-code", **extra})


def messages_of(response):
    return [str(m) for m in get_messages(response.wsgi_request)]


# -- Tugma va sozlama ---------------------------------------------------------


def test_button_is_hidden_when_credentials_are_unset(client):
    """Rekvizitsiz muhitda tugma umuman chizilmaydi — bosib bo'lmaydigan
    tugma "ishlamayapti" degan shikoyat yasaydi."""
    body = client.get(reverse("accounts:login")).content.decode()

    assert "google_oauth" not in body
    assert "Sign in with Google" not in body


def test_button_is_shown_when_credentials_are_set(client, google):
    google()

    body = client.get(reverse("accounts:login")).content.decode()

    assert reverse(START) in body


def test_routes_404_when_not_configured(client):
    assert client.post(reverse(START)).status_code == 404
    assert client.get(reverse(CALLBACK)).status_code == 404


# -- Boshlash -----------------------------------------------------------------


def test_start_requires_post(client, google):
    """GET bo'lsa istalgan sahifadagi rasm uni chaqira olardi (login-CSRF)."""
    google()

    assert client.get(reverse(START)).status_code == 405


def test_start_redirects_to_google_with_the_right_parameters(client, google):
    google()

    state, location = start(client)

    assert location.startswith(oauth.AUTHORIZATION_ENDPOINT)
    assert f"state={state}" in location
    assert "scope=openid+email" in location
    # `profile` so'ralmaydi — hisob allaqachon bor, ism/rasm kerak emas.
    assert "profile" not in location
    assert "response_type=code" in location


def test_redirect_uri_has_no_language_prefix(client, google):
    """Google `redirect_uri` ni belgima-belgi solishtiradi.

    Manzil `i18n_patterns` ichida bo'lsa ruscha foydalanuvchi uchun
    `/ru/accounts/google/callback/` chiqardi va har muhit uchun uchta manzil
    ro'yxatdan o'tkazish kerak bo'lardi.
    """
    google()

    _state, location = start(client)

    assert "%2Faccounts%2Fgoogle%2Fcallback%2F" in location
    assert "%2Fru%2F" not in location
    assert "%2Fen%2F" not in location


def test_start_remembers_the_language(client, google):
    google()
    client.cookies["moot_language"] = "ru"

    client.post(reverse(START))

    assert client.session["google_oauth"]["language"] == "ru"


# -- Callback: muvaffaqiyat ---------------------------------------------------


def test_callback_signs_in_an_existing_user(client, google, make_user):
    user = make_user(email="rep5000001@example.test")
    google(email=user.email)
    state, _location = start(client)

    response = callback(client, state)

    assert response.status_code == 302
    assert client.session["_auth_user_id"] == str(user.pk)


def test_callback_never_creates_a_user(client, google):
    """Rolni faqat tashkilotchi bera oladi, OAuth provayderi emas."""
    google(email="notanaccount@example.test")
    before = User.objects.count()
    state, _location = start(client)

    response = callback(client, state)

    assert User.objects.count() == before
    assert "_auth_user_id" not in client.session
    assert any("register" in m.lower() for m in messages_of(response))


def test_callback_confirms_an_unverified_address(client, google, make_user):
    """Google pochta qutisiga egalikni isbotladi — bu bizning havolamizdan
    kuchliroq dalil."""
    user = make_user(email="rep5000002@example.test", verified=False)
    google(email=user.email)
    state, _location = start(client)

    callback(client, state)

    user.refresh_from_db()
    assert user.is_email_verified


def test_callback_stores_the_google_sub_on_first_sign_in(client, google, make_user):
    user = make_user(email="rep5000003@example.test")
    google(email=user.email)
    state, _location = start(client)

    callback(client, state)

    user.refresh_from_db()
    assert user.google_sub == SUB


# -- Callback: rad etish ------------------------------------------------------


def test_callback_rejects_a_blocked_account(client, google, make_user):
    """`django.contrib.auth.login()` `is_active` ni TEKSHIRMAYDI.

    U tekshiruv `ModelBackend.user_can_authenticate()` ichida, biz esa
    `authenticate()` ni chaqirmaymiz — ya'ni aniq tekshiruvsiz bloklangan
    foydalanuvchi Google orqali kirib ketardi.
    """
    user = make_user(email="rep5000004@example.test", is_active=False)
    google(email=user.email)
    state, _location = start(client)

    response = callback(client, state)

    assert "_auth_user_id" not in client.session
    assert any("blocked" in m.lower() for m in messages_of(response))


def test_callback_rejects_a_different_google_account_for_the_same_address(
    client, google, make_user
):
    """Google Workspace manzilini domen administratori boshqa odamga bera
    oladi — `sub` bo'lmasa bu parolsiz hisob egallash bo'lardi."""
    user = make_user(email="rep5000005@example.test")
    user.google_sub = "000000000000000000"
    user.save(update_fields=["google_sub"])
    google(email=user.email, sub=SUB)
    state, _location = start(client)

    response = callback(client, state)

    assert "_auth_user_id" not in client.session
    assert AuditLog.objects.filter(action="auth.google_login_denied").exists()
    assert messages_of(response)


def test_callback_rejects_an_unverified_google_address(client, google, make_user):
    user = make_user(email="rep5000006@example.test")
    google(email=user.email, verified=False)
    state, _location = start(client)

    response = callback(client, state)

    assert "_auth_user_id" not in client.session
    assert any("not confirmed" in m.lower() for m in messages_of(response))


@pytest.mark.parametrize("sent_state", ["", "forged-state"])
def test_callback_rejects_a_bad_state(client, google, make_user, sent_state):
    make_user(email="rep5000007@example.test")
    google(email="rep5000007@example.test")
    start(client)

    response = client.get(reverse(CALLBACK), {"state": sent_state, "code": "auth-code"})

    assert "_auth_user_id" not in client.session
    assert response.status_code == 302


def test_state_is_single_use(client, google, make_user):
    """Qaytarilgan `code` ni takroran ishlatib bo'lmasligi kerak."""
    user = make_user(email="rep5000008@example.test")
    google(email=user.email)
    state, _location = start(client)
    callback(client, state)
    client.logout()

    response = callback(client, state)

    assert "_auth_user_id" not in client.session
    assert response.status_code == 302


def test_callback_handles_a_cancelled_sign_in(client, google):
    google()
    state, _location = start(client)

    response = client.get(reverse(CALLBACK), {"state": state, "error": "access_denied"})

    assert response.status_code == 302
    assert any("cancel" in m.lower() for m in messages_of(response))


def test_callback_survives_google_being_unreachable(client, google, make_user, monkeypatch):
    make_user(email="rep5000009@example.test")
    google(email="rep5000009@example.test")

    def explode(code, redirect_uri):
        raise oauth.OAuthError("boom")

    monkeypatch.setattr(oauth, "exchange_code", explode)
    state, _location = start(client)

    response = callback(client, state)

    assert response.status_code == 302
    assert "_auth_user_id" not in client.session


# -- Audit va sirlar ----------------------------------------------------------


def test_successful_sign_in_is_audited(client, google, make_user):
    user = make_user(email="rep5000010@example.test")
    google(email=user.email)
    state, _location = start(client)

    callback(client, state)

    entry = AuditLog.objects.get(action="auth.google_login")
    assert entry.after_data["email"] == user.email


def test_audit_never_carries_a_token_or_the_full_sub(client, google, make_user, caplog):
    user = make_user(email="rep5000011@example.test")
    google(email=user.email)
    state, _location = start(client)

    callback(client, state)

    payloads = " ".join(str(e.after_data) + str(e.before_data) for e in AuditLog.objects.all())
    assert FAKE_ACCESS_TOKEN not in payloads
    assert FAKE_CLIENT_SECRET not in payloads
    assert state not in payloads
    # To'liq `sub` ham yozilmaydi — faqat oxirgi belgilari (TZ §21).
    assert SUB not in payloads
    assert SUB[-6:] in payloads
    assert FAKE_ACCESS_TOKEN not in caplog.text


def test_sign_in_clears_an_axes_lockout(client, google, make_user, monkeypatch):
    """Parolini unutgan odam Google bilan kirsa, blok qolib ketmasligi kerak —
    aks holda u keyin parol bilan kira olmaydi va sababini ko'rmaydi."""
    user = make_user(email="rep5000012@example.test")
    google(email=user.email)
    cleared = []
    monkeypatch.setattr(services, "clear_lockout", lambda u: cleared.append(u.pk))
    state, _location = start(client)

    callback(client, state)

    assert cleared == [user.pk]


def test_an_admin_may_also_sign_in_with_google(client, google, make_user):
    """Rol Google orqali BERILMAYDI, lekin mavjud rol bilan kirish ishlaydi."""
    admin = make_user(role=Roles.ADMIN, email="admin5000001@example.test")
    google(email=admin.email)
    state, _location = start(client)

    callback(client, state)

    assert client.session["_auth_user_id"] == str(admin.pk)
