from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"

    def ready(self) -> None:
        # Importing the module is what registers the two `@register_context_builder`
        # callables. Without this the confirmation and reset mails would render
        # with no link in them — and nothing would raise, because a missing
        # template variable renders as an empty string.
        from apps.accounts import emails  # noqa: F401
