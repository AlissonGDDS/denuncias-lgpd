from django.apps import AppConfig


class DenunciasConfig(AppConfig):
    name = "denuncias"
    verbose_name = "Denúncias"

    def ready(self):
        from . import signals  # noqa: F401  (liga o registro automático de login/logout)
