"""Controle de acesso: só quem é Analista (ou administrador) lê e trata denúncias."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .auditoria import registrar
from .models import LogAuditoria

GRUPO_ANALISTAS = "Analistas"


def eh_analista(user) -> bool:
    if not (user and user.is_authenticated and user.is_active):
        return False
    return user.is_superuser or user.groups.filter(name=GRUPO_ANALISTAS).exists()


def analista_required(view):
    """Exige: 1) estar logado, 2) ser analista. Tentativas negadas ficam registradas."""

    @login_required
    @wraps(view)
    def envolvido(request, *args, **kwargs):
        if not eh_analista(request.user):
            registrar(LogAuditoria.Acao.ACESSO_NEGADO, request=request, detalhe=request.path)
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return envolvido


def superusuario_required(view):
    @login_required
    @wraps(view)
    def envolvido(request, *args, **kwargs):
        if not request.user.is_superuser:
            registrar(LogAuditoria.Acao.ACESSO_NEGADO, request=request, detalhe=request.path)
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return envolvido
