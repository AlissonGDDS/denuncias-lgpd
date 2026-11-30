"""Registro da trilha de auditoria: quem fez o quê, quando e de onde."""
from .models import LogAuditoria


def _ip(request):
    if request is None:
        return None
    # Atrás de um proxy/servidor web, configure-o para repassar o IP real corretamente.
    return request.META.get("REMOTE_ADDR") or None


def registrar(acao, *, request=None, usuario=None, protocolo="", detalhe="", usuario_nome=""):
    if usuario is None and request is not None:
        candidato = getattr(request, "user", None)
        if candidato is not None and candidato.is_authenticated:
            usuario = candidato

    LogAuditoria.objects.create(
        usuario=usuario,
        usuario_nome=usuario.get_username() if usuario else usuario_nome[:150],
        acao=acao,
        protocolo=protocolo,
        ip=_ip(request),
        detalhe=detalhe[:200],
    )
