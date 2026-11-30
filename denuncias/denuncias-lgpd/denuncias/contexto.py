"""Dados que ficam disponíveis em TODAS as páginas (o topo e o rodapé usam)."""
from django.conf import settings


def site(request):
    return {
        "nome_site": settings.NOME_SITE,
        "encarregado_email": settings.ENCARREGADO_EMAIL,
    }
