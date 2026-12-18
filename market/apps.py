from django.apps import AppConfig


class MarketConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "market"
    verbose_name = "Аналог"

    def ready(self):
        from . import signals  # noqa: F401

        from django.db.backends.signals import connection_created
        from .database import sqlite_unicode

        connection_created.connect(sqlite_unicode, dispatch_uid="analog_sqlite_unicode")
