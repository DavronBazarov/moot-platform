from apps.notifications.services import unread_count


def notifications(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"unread_notifications": 0}
    return {"unread_notifications": unread_count(request.user)}
