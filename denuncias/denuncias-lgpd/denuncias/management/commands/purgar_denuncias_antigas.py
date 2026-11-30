"""Elimina denúncias encerradas depois do prazo de retenção.

LGPD, princípios da Necessidade e da Finalidade (e art. 16: eliminar dados quando
a finalidade termina). Use --simular para só ver o que seria apagado.

Exemplo:  python manage.py purgar_denuncias_antigas --simular
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from denuncias.auditoria import registrar
from denuncias.models import Denuncia, LogAuditoria


class Command(BaseCommand):
    help = "Elimina denúncias concluídas/arquivadas mais antigas que o prazo de retenção."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=settings.RETENCAO_DIAS)
        parser.add_argument("--simular", action="store_true", help="Só mostra, não apaga.")

    def handle(self, *args, **opcoes):
        limite = timezone.now() - timedelta(days=opcoes["dias"])
        alvo = Denuncia.objects.filter(
            status__in=[Denuncia.Status.CONCLUIDA, Denuncia.Status.ARQUIVADA],
            atualizado_em__lt=limite,
        ).defer("descricao", "nome_denunciante", "contato_denunciante")

        lista = list(alvo)  # fixa a lista antes de apagar, para a contagem final ficar certa
        for denuncia in lista:
            self.stdout.write(f"{denuncia.protocolo} (encerrada em {denuncia.atualizado_em:%d/%m/%Y})")
            if not opcoes["simular"]:
                registrar(LogAuditoria.Acao.ELIMINAR, protocolo=denuncia.protocolo,
                          usuario_nome="sistema", detalhe=f"retenção de {opcoes['dias']} dias")
                denuncia.delete()

        verbo = "seriam eliminadas" if opcoes["simular"] else "eliminadas"
        self.stdout.write(self.style.SUCCESS(f"{len(lista)} denúncia(s) {verbo}."))
