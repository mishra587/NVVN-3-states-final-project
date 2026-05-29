from django.apps import AppConfig


class PowerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "power"

    def ready(self):
        try:
            import power.tasks
            import power.tasks.schedulers
        except Exception:
            pass

