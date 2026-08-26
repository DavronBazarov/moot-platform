"""Admin-facing read-only AuditLog viewer UI tests (TZ FR-AUD-001..003).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.audit.management_urls` is not yet wired into `config/urls.py`
(integration step, out of this task's file ownership — see the docstring in
`apps/audit/management_urls.py`). Until
`path("", include("apps.audit.management_urls"))` is added there, the
`audit_mgmt:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that is expected until the integration step runs (mirrors
apps/appeals/tests/test_management_appeals.py).
"""

from __future__ import annotations

import pytest
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.audit.services import log_action
from apps.common.tests.helpers import email, email_for_role

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret


def _make_user(role: str, **overrides) -> User:
    user_email = overrides.pop("email", None) or email_for_role(role)
    return User.objects.create_user(email=user_email, password=PASSWORD, role=role, **overrides)


def test_list_admin_only(client):
    log_action(actor=None, action="team.submitted", object_type="Team", object_id="1")
    team_user = _make_user(Roles.TEAM)
    client.force_login(team_user)

    response = client.get(reverse("audit_mgmt:list"))

    assert response.status_code == 403


def test_list_admin_allowed(client):
    admin = _make_user(Roles.ADMIN)
    log_action(actor=admin, action="team.approved", object_type="Team", object_id="42")
    client.force_login(admin)

    response = client.get(reverse("audit_mgmt:list"))

    assert response.status_code == 200
    assert "team.approved" in response.content.decode()


def test_search_filters_by_actor_email(client):
    """Qidiruv `actor__email` bo'yicha ketadi.

    Qidiriladigan manzil ataylab "search-target" lokal qismi bilan —
    `email_for_role` hech qachon bunday prefiks bermaydi, ya'ni ikkinchi
    administrator tasodifan bir xil manzil bo'lagiga ega bo'lib qololmaydi.
    """
    admin = _make_user(Roles.ADMIN, email=email(4242, "search-target"))
    other_admin = _make_user(Roles.ADMIN)
    log_action(actor=admin, action="team.approved", object_type="Team", object_id="1")
    log_action(actor=other_admin, action="team.rejected", object_type="Team", object_id="2")
    client.force_login(admin)

    response = client.get(reverse("audit_mgmt:list"), {"q": "search-target0004242"})

    actions = [entry.action for entry in response.context["audit_logs"]]
    assert actions == ["team.approved"]


def test_search_filters_by_actor_name(client):
    """Jadvalda ijrochi ismi ko'rinadi, demak qidiruv ham ismni bilishi kerak."""
    admin = _make_user(Roles.ADMIN)
    admin.first_name, admin.last_name = "Kamola", "Rasulova"
    admin.save(update_fields=["first_name", "last_name"])
    other_admin = _make_user(Roles.ADMIN)
    other_admin.first_name, other_admin.last_name = "Rustam", "Aliyev"
    other_admin.save(update_fields=["first_name", "last_name"])
    log_action(actor=admin, action="team.approved", object_type="Team", object_id="1")
    log_action(actor=other_admin, action="team.rejected", object_type="Team", object_id="2")
    client.force_login(admin)

    for query in ("Kamola", "rasulova"):
        response = client.get(reverse("audit_mgmt:list"), {"q": query})
        actions = [entry.action for entry in response.context["audit_logs"]]
        assert actions == ["team.approved"], query


def test_action_filter(client):
    admin = _make_user(Roles.ADMIN)
    log_action(actor=admin, action="team.approved", object_type="Team", object_id="1")
    log_action(actor=admin, action="team.rejected", object_type="Team", object_id="2")
    client.force_login(admin)

    response = client.get(reverse("audit_mgmt:list"), {"action": "team.rejected"})

    actions = [entry.action for entry in response.context["audit_logs"]]
    assert actions == ["team.rejected"]


def test_detail_renders_before_after_json(client):
    admin = _make_user(Roles.ADMIN)
    entry = log_action(
        actor=admin,
        action="team.status_changed",
        object_type="Team",
        object_id="7",
        before={"status": "submitted"},
        after={"status": "approved"},
    )
    client.force_login(admin)

    response = client.get(reverse("audit_mgmt:detail", args=[entry.pk]))

    assert response.status_code == 200
    content = response.content.decode()
    assert "submitted" in content
    assert "approved" in content


def test_no_edit_or_delete_routes_exist():
    """FR-AUD-003: only list/detail names are registered for audit_mgmt."""
    from apps.audit.management_urls import urlpatterns

    names = {pattern.name for pattern in urlpatterns}
    assert names == {"list", "detail"}
