"""Limite de tentativas por visitante (contra spam e adivinhação de senha).

LGPD, minimização: não guardamos o IP de quem denuncia. O contador usa só um
"embaralhado" (hash) do IP, na memória, que some sozinho depois do prazo.
"""
import hashlib

from django.conf import settings
from django.core.cache import cache


def _chave(escopo, request):
    ip = request.META.get("REMOTE_ADDR", "")
    h = hashlib.sha256((settings.SECRET_KEY + ip).encode()).hexdigest()[:32]
    return f"limite:{escopo}:{h}"


def excedeu(escopo, request, limite) -> bool:
    return cache.get(_chave(escopo, request), 0) >= limite


def contar(escopo, request, janela_segundos) -> None:
    chave = _chave(escopo, request)
    cache.add(chave, 0, janela_segundos)  # só cria se ainda não existir
    cache.incr(chave)
