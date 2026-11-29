from django.apps import AppConfig


class PaginasConfig(AppConfig):
    name = 'paginas'

    def ready(self):
        from . import signals  # noqa: F401
