"""Modelos (tabelas) do sistema.

Três tabelas:
- Denuncia:     a denúncia em si (dados sensíveis ficam criptografados)
- Andamento:    histórico de status e mensagens de cada denúncia
- LogAuditoria: registro de "quem acessou o quê e quando" (não pode ser alterado)
"""
import secrets

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models

from .fields import EncryptedTextField

# Sem letras/números parecidos (0/O, 1/I) para ninguém errar ao copiar a senha.
ALFABETO_SENHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def gerar_protocolo() -> str:
    return "DEN-" + secrets.token_hex(5).upper()


def gerar_senha() -> str:
    """Senha de acompanhamento no formato XXXX-XXXX-XXXX (60 bits de aleatoriedade)."""
    grupos = ("".join(secrets.choice(ALFABETO_SENHA) for _ in range(4)) for _ in range(3))
    return "-".join(grupos)


class Denuncia(models.Model):
    class Vinculo(models.TextChoices):
        COLABORADOR = "colaborador", "Colaborador(a) da empresa"
        PARCEIRO = "parceiro", "Parceiro ou prestador de serviço"
        TERCEIRO = "terceiro", "Terceiro (outra pessoa)"

    class Tipo(models.TextChoices):
        VAZAMENTO = "vazamento", "Vazamento de dados"
        PRATICA = "pratica", "Prática inadequada de segurança"
        SUSPEITA = "suspeita", "Atividade suspeita"

    class Status(models.TextChoices):
        RECEBIDA = "recebida", "Recebida"
        EM_ANALISE = "em_analise", "Em análise"
        EM_TRATAMENTO = "em_tratamento", "Em tratamento"
        CONCLUIDA = "concluida", "Concluída"
        ARQUIVADA = "arquivada", "Arquivada"

    protocolo = models.CharField(max_length=20, unique=True, default=gerar_protocolo, editable=False)
    vinculo = models.CharField(max_length=20, choices=Vinculo.choices)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    empresa = models.CharField("empresa ou área envolvida", max_length=200)
    data_ocorrencia = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEBIDA)

    # Dados sensíveis: criptografados no banco
    descricao = EncryptedTextField()
    nome_denunciante = EncryptedTextField(blank=True, default="")
    contato_denunciante = EncryptedTextField(blank=True, default="")

    # Se True, nenhum dado de identificação foi guardado (ou foi apagado depois)
    anonima = models.BooleanField(default=True)
    # Base legal "consentimento" (art. 7º, I): quando e se o titular autorizou
    consentimento_em = models.DateTimeField(null=True, blank=True)

    # A senha de acompanhamento NUNCA é guardada, só o "hash" (como as senhas do Django)
    senha_hash = models.CharField(max_length=128, editable=False)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return self.protocolo

    def definir_senha(self, senha: str) -> None:
        self.senha_hash = make_password(senha)

    def confere_senha(self, senha: str) -> bool:
        return check_password(senha, self.senha_hash)


class Andamento(models.Model):
    """Cada mudança de status. A mensagem pública o denunciante enxerga; a nota interna, não."""

    denuncia = models.ForeignKey(Denuncia, on_delete=models.CASCADE, related_name="andamentos")
    status = models.CharField(max_length=20, choices=Denuncia.Status.choices)
    mensagem_publica = models.TextField(blank=True)
    nota_interna = EncryptedTextField(blank=True, default="")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criado_em", "id"]


class LogAuditoria(models.Model):
    """Trilha de auditoria: só se escreve, nunca se edita nem se apaga pelo sistema."""

    class Acao(models.TextChoices):
        LOGIN = "login", "Login"
        LOGIN_FALHA = "login_falha", "Tentativa de login falhou"
        LOGOUT = "logout", "Logout"
        ACESSO_NEGADO = "acesso_negado", "Acesso negado"
        VER_LISTA = "ver_lista", "Viu a lista de denúncias"
        VER_DENUNCIA = "ver_denuncia", "Abriu uma denúncia"
        ALTERAR_STATUS = "alterar_status", "Alterou o andamento"
        VER_AUDITORIA = "ver_auditoria", "Consultou a auditoria"
        REVOGAR_CONSENTIMENTO = "revogar_consentimento", "Titular removeu os próprios dados"
        ELIMINAR = "eliminar", "Denúncia eliminada (prazo de retenção)"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    usuario_nome = models.CharField(max_length=150, blank=True)  # cópia: sobrevive se o usuário for apagado
    acao = models.CharField(max_length=30, choices=Acao.choices)
    protocolo = models.CharField(max_length=20, blank=True)  # cópia: sobrevive se a denúncia for eliminada
    ip = models.GenericIPAddressField(null=True, blank=True)
    detalhe = models.CharField(max_length=200, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em", "-id"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("Registros de auditoria não podem ser alterados.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Registros de auditoria não podem ser apagados.")
