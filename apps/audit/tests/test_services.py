import pytest

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.audit.services import log_action
from apps.common.tests.helpers import ADMIN_PREFIX, next_phone

pytestmark = pytest.mark.django_db


def test_log_action_with_object():
    actor = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    entry = log_action(
        actor=actor,
        action="team.status_changed",
        obj=actor,
        before={"status": "Submitted"},
        after={"status": "Approved"},
        reason="valid application",
    )
    assert entry.object_type == "User"
    assert entry.object_id == str(actor.pk)
    assert entry.before_data == {"status": "Submitted"}
    assert AuditLog.objects.count() == 1


def test_log_action_anonymous_actor():
    entry = log_action(actor=None, action="auth.login_failed", object_type="User", object_id="?")
    assert entry.actor is None
