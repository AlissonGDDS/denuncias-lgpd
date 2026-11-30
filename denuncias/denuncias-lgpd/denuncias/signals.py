"""Registra login, logout e tentativas de login falhas automaticamente."""
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .auditoria import registrar
from .models import LogAuditoria


@receiver(user_logged_in)
def ao_entrar(sender, request, user, **kwargs):
    registrar(LogAuditoria.Acao.LOGIN, request=request, usuario=user)


@receiver(user_logged_out)
def ao_sair(sender, request, user, **kwargs):
    if user is not None:
        registrar(LogAuditoria.Acao.LOGOUT, request=request, usuario=user)


@receiver(user_login_failed)
def ao_falhar(sender, credentials, request=None, **kwargs):
    tentado = str(credentials.get("username", ""))
    registrar(LogAuditoria.Acao.LOGIN_FALHA, request=request, usuario_nome=tentado)
