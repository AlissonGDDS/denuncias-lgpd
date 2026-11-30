"""Regras de negócio. As telas (HTML) e a API usam as MESMAS funções daqui,
então a regra fica escrita em um lugar só."""
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from .models import Andamento, Denuncia, LogAuditoria, gerar_senha
from .auditoria import registrar

_hash_falso = None


def erros_identificacao(anonima, nome, contato, consentimento) -> dict:
    """Quem NÃO é anônimo precisa dar um contato e consentir com o uso dos dados."""
    erros = {}
    if not anonima:
        if not (nome or contato):
            erros["contato"] = "Informe ao menos um meio de contato ou marque a denúncia como anônima."
        if not consentimento:
            erros["consentimento"] = "Sem o seu consentimento não podemos guardar seus dados. Marque a opção ou envie como anônima."
    return erros


@transaction.atomic
def criar_denuncia(*, vinculo, tipo, empresa, descricao, data_ocorrencia=None,
                   anonima=True, nome="", contato="", consentimento=False):
    """Cria a denúncia e devolve (denuncia, senha). A senha só existe neste momento."""
    if not anonima and erros_identificacao(anonima, nome, contato, consentimento):
        raise ValueError("Denúncia identificada exige contato e consentimento.")

    if anonima:
        # Minimização: se é anônima, descartamos qualquer dado de identificação recebido
        nome = contato = ""
        consentimento_em = None
    else:
        consentimento_em = timezone.now()

    senha = gerar_senha()
    denuncia = Denuncia(
        vinculo=vinculo, tipo=tipo, empresa=empresa.strip(), descricao=descricao.strip(),
        data_ocorrencia=data_ocorrencia, anonima=anonima,
        nome_denunciante=nome.strip(), contato_denunciante=contato.strip(),
        consentimento_em=consentimento_em,
    )
    denuncia.definir_senha(senha)
    denuncia.save()

    Andamento.objects.create(
        denuncia=denuncia, status=Denuncia.Status.RECEBIDA,
        mensagem_publica="Denúncia recebida. Ela será analisada pela equipe responsável.",
    )
    return denuncia, senha


def buscar_para_acompanhamento(protocolo, senha):
    """Devolve a denúncia se protocolo + senha estiverem certos; senão, None."""
    global _hash_falso
    protocolo = (protocolo or "").strip().upper()
    senha = (senha or "").strip().upper()

    denuncia = Denuncia.objects.filter(protocolo=protocolo).first()
    if denuncia is None:
        # Gasta o mesmo tempo de uma verificação real, para não revelar se o protocolo existe
        if _hash_falso is None:
            _hash_falso = make_password("senha-falsa")
        check_password(senha, _hash_falso)
        return None
    return denuncia if denuncia.confere_senha(senha) else None


@transaction.atomic
def registrar_andamento(denuncia, *, autor, status, mensagem_publica="", nota_interna=""):
    if status not in Denuncia.Status.values:
        raise ValueError("Status inválido.")
    andamento = Andamento.objects.create(
        denuncia=denuncia, status=status, autor=autor,
        mensagem_publica=mensagem_publica.strip(), nota_interna=nota_interna.strip(),
    )
    denuncia.status = status
    denuncia.save(update_fields=["status", "atualizado_em"])
    return andamento


@transaction.atomic
def remover_identificacao(denuncia):
    """Direito do titular (art. 18): revogar o consentimento e apagar os próprios dados.

    O registro de auditoria é gravado SEM o IP: quem denuncia não é rastreado."""
    denuncia.nome_denunciante = ""
    denuncia.contato_denunciante = ""
    denuncia.anonima = True
    denuncia.consentimento_em = None
    denuncia.save(update_fields=["nome_denunciante", "contato_denunciante",
                                 "anonima", "consentimento_em", "atualizado_em"])
    Andamento.objects.create(
        denuncia=denuncia, status=denuncia.status,
        mensagem_publica="Seus dados de identificação foram removidos a seu pedido. A denúncia segue de forma anônima.",
    )
    registrar(LogAuditoria.Acao.REVOGAR_CONSENTIMENTO, protocolo=denuncia.protocolo, usuario_nome="titular")
