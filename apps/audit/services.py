from apps.audit.models import AuditLog


def log_action(
    *,
    actor,
    action: str,
    obj=None,
    object_type: str = "",
    object_id: str = "",
    before: dict | None = None,
    after: dict | None = None,
    reason: str = "",
    request=None,
) -> AuditLog:
    """Muhim amalni audit logga yozadi (TZ FR-AUD-001, FR-AUD-002).

    `obj` berilsa object_type/object_id undan olinadi; `request` berilsa IP va
    user-agent avtomatik yoziladi.
    """
    if obj is not None:
        object_type = obj.__class__.__name__
        object_id = str(obj.pk)

    ip_address = None
    user_agent = ""
    if request is not None:
        # Proksi orqasida REMOTE_ADDR — nginx konteyneri IP'si; X-Real-IP nginx
        # tomonidan qayta yoziladi, shuning uchun ishonchli (§18.7).
        ip_address = request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:1000]

    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        object_type=object_type,
        object_id=object_id,
        before_data=before,
        after_data=after,
        reason=reason,
        ip_address=ip_address,
        user_agent=user_agent,
    )
