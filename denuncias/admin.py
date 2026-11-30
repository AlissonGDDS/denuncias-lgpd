"""Painel de administração do Django.

De propósito, Denuncia NÃO é registrada aqui: o admin permitiria ler denúncias
sem passar pelo painel de analistas e, portanto, sem deixar rastro na auditoria.
O admin serve para gerenciar usuários/grupos e para consultar a auditoria (somente leitura).
"""
from django.contrib import admin

from .models import LogAuditoria


@admin.register(LogAuditoria)
class LogAuditoriaAdmin(admin.ModelAdmin):
    list_display = ("criado_em", "usuario_nome", "acao", "protocolo", "ip", "detalhe")
    list_filter = ("acao",)
    search_fields = ("usuario_nome", "protocolo")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
