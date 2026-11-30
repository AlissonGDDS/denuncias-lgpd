"""Testes automáticos: provam que as regras da LGPD realmente funcionam.

Rodar:  python manage.py test
"""
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from . import services
from .models import Denuncia, LogAuditoria

# Troca o algoritmo de senha por um rápido, só nos testes (o real é lento de propósito)
SENHA_RAPIDA = override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])

DADOS = {
    "vinculo": "colaborador", "tipo": "vazamento", "empresa": "Empresa Teste",
    "descricao": "Uma planilha com CPFs foi enviada para um e-mail externo.",
}


def criar_analista(nome="ana"):
    usuario = get_user_model().objects.create_user(nome, password="senha-forte-123")
    usuario.groups.add(Group.objects.get(name="Analistas"))
    return usuario


class BaseTeste(TestCase):
    def setUp(self):
        cache.clear()  # zera os contadores de limite entre um teste e outro


@SENHA_RAPIDA
class CriptografiaEAnonimatoTests(BaseTeste):
    def test_dados_sensiveis_ficam_ilegiveis_no_banco(self):
        denuncia, _ = services.criar_denuncia(
            **DADOS, anonima=False, nome="Maria Silva", contato="maria@email.com", consentimento=True,
        )
        with connection.cursor() as cursor:  # lê "cru", como quem abre o arquivo do banco
            cursor.execute("SELECT descricao, nome_denunciante, contato_denunciante FROM denuncias_denuncia")
            linha = " ".join(cursor.fetchone())
        self.assertNotIn("planilha", linha)
        self.assertNotIn("Maria", linha)
        self.assertNotIn("maria@email.com", linha)
        # ...mas o sistema, com a chave, lê normalmente
        denuncia.refresh_from_db()
        self.assertEqual(denuncia.nome_denunciante, "Maria Silva")
        self.assertIn("planilha", denuncia.descricao)

    def test_denuncia_anonima_descarta_dados_de_identificacao(self):
        denuncia, _ = services.criar_denuncia(**DADOS, anonima=True, nome="Fulano", contato="f@x.com")
        denuncia.refresh_from_db()
        self.assertEqual(denuncia.nome_denunciante, "")
        self.assertEqual(denuncia.contato_denunciante, "")
        self.assertIsNone(denuncia.consentimento_em)

    def test_senha_nao_e_guardada_em_texto_puro(self):
        denuncia, senha = services.criar_denuncia(**DADOS)
        self.assertNotIn(senha, denuncia.senha_hash)
        self.assertTrue(denuncia.confere_senha(senha))
        self.assertFalse(denuncia.confere_senha("ERRADA"))

    def test_identificada_exige_consentimento_e_contato(self):
        with self.assertRaises(ValueError):
            services.criar_denuncia(**DADOS, anonima=False, nome="Maria", contato="m@x.com", consentimento=False)
        with self.assertRaises(ValueError):
            services.criar_denuncia(**DADOS, anonima=False, consentimento=True)


@SENHA_RAPIDA
class TelasPublicasTests(BaseTeste):
    FORM = {**DADOS, "anonima": "on"}

    def test_fluxo_denunciar_e_acompanhar(self):
        resposta = self.client.post(reverse("nova_denuncia"), self.FORM, follow=True)
        self.assertContains(resposta, "Denúncia enviada")
        recibo = resposta.context["recibo"]

        # Depois de mostrada uma vez, a senha some
        self.assertRedirects(self.client.get(reverse("confirmacao")), reverse("home"))

        ok = self.client.post(reverse("acompanhar"), {"protocolo": recibo["protocolo"], "senha": recibo["senha"]})
        self.assertContains(ok, "Recebida")

    def test_botao_de_tema_aparece_nas_paginas(self):
        for nome in ("home", "nova_denuncia", "acompanhar", "privacidade", "login"):
            self.assertContains(self.client.get(reverse(nome)), 'id="botao-tema"')

    def test_nome_do_site_vem_da_configuracao(self):
        with self.settings(NOME_SITE="Voz Segura"):
            resposta = self.client.get(reverse("home"))
        self.assertContains(resposta, "Voz Segura")
        self.assertNotContains(resposta, "Canal Seguro")

    def test_pagina_lgpd_tem_termos_politica_e_prazo(self):
        resposta = self.client.get(reverse("privacidade"))
        self.assertContains(resposta, "Termos de Uso e Política de Privacidade")
        self.assertContains(resposta, "Da lei ao sistema")
        self.assertContains(resposta, "730 dias")

    def test_menu_marca_a_pagina_atual(self):
        resposta = self.client.get(reverse("acompanhar"))
        self.assertContains(resposta, 'class="ativo" aria-current="page"')

    def test_acompanhar_aceita_minusculas_e_espacos(self):
        denuncia, senha = services.criar_denuncia(**DADOS)
        resposta = self.client.post(
            reverse("acompanhar"), {"protocolo": f" {denuncia.protocolo.lower()} ", "senha": senha.lower()},
        )
        self.assertContains(resposta, denuncia.protocolo)

    def test_senha_errada_nao_mostra_nada(self):
        denuncia, _ = services.criar_denuncia(**DADOS)
        resposta = self.client.post(reverse("acompanhar"), {"protocolo": denuncia.protocolo, "senha": "AAAA-BBBB-CCCC"})
        self.assertContains(resposta, "Protocolo ou senha incorretos")
        self.assertNotContains(resposta, "Andamento")

    def test_bloqueia_depois_de_muitas_tentativas_erradas(self):
        for _ in range(10):
            self.client.post(reverse("acompanhar"), {"protocolo": "DEN-0000000000", "senha": "X"})
        resposta = self.client.post(reverse("acompanhar"), {"protocolo": "DEN-0000000000", "senha": "X"})
        self.assertEqual(resposta.status_code, 429)

    def test_limite_de_denuncias_por_hora(self):
        for _ in range(5):
            self.client.post(reverse("nova_denuncia"), self.FORM)
        self.assertEqual(self.client.post(reverse("nova_denuncia"), self.FORM).status_code, 429)

    def test_formulario_rejeita_identificada_sem_consentimento(self):
        dados = {**DADOS, "nome": "Maria", "contato": "m@x.com"}  # sem "anonima" e sem "consentimento"
        resposta = self.client.post(reverse("nova_denuncia"), dados)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Denuncia.objects.count(), 0)

    def test_titular_apaga_os_proprios_dados(self):
        denuncia, senha = services.criar_denuncia(
            **DADOS, anonima=False, nome="Maria", contato="m@x.com", consentimento=True,
        )
        self.client.post(reverse("acompanhar"), {
            "protocolo": denuncia.protocolo, "senha": senha, "acao": "remover_dados",
        })
        denuncia.refresh_from_db()
        self.assertTrue(denuncia.anonima)
        self.assertEqual(denuncia.nome_denunciante, "")
        self.assertEqual(denuncia.contato_denunciante, "")
        log = LogAuditoria.objects.get(acao="revogar_consentimento", protocolo=denuncia.protocolo)
        self.assertIsNone(log.ip)  # quem denuncia não é rastreado por IP

    def test_denunciante_nao_ve_nota_interna(self):
        denuncia, senha = services.criar_denuncia(**DADOS)
        services.registrar_andamento(
            denuncia, autor=criar_analista(), status="em_analise",
            mensagem_publica="Estamos analisando.", nota_interna="SEGREDO-INTERNO",
        )
        resposta = self.client.post(reverse("acompanhar"), {"protocolo": denuncia.protocolo, "senha": senha})
        self.assertContains(resposta, "Estamos analisando.")
        self.assertNotContains(resposta, "SEGREDO-INTERNO")


@SENHA_RAPIDA
class ControleDeAcessoTests(BaseTeste):
    def setUp(self):
        super().setUp()
        self.denuncia, _ = services.criar_denuncia(**DADOS)
        self.url_detalhe = reverse("painel_detalhe", args=[self.denuncia.protocolo])

    def test_visitante_vai_para_o_login(self):
        resposta = self.client.get(reverse("painel_lista"))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn(reverse("login"), resposta.url)

    def test_usuario_comum_recebe_403_e_fica_registrado(self):
        get_user_model().objects.create_user("intruso", password="senha-forte-123")
        self.client.login(username="intruso", password="senha-forte-123")
        self.assertEqual(self.client.get(self.url_detalhe).status_code, 403)
        self.assertTrue(LogAuditoria.objects.filter(acao="acesso_negado", usuario_nome="intruso").exists())

    def test_analista_le_a_denuncia_e_o_acesso_e_registrado(self):
        criar_analista()
        self.client.login(username="ana", password="senha-forte-123")
        resposta = self.client.get(self.url_detalhe)
        self.assertContains(resposta, "planilha com CPFs")
        self.assertTrue(LogAuditoria.objects.filter(
            acao="ver_denuncia", usuario_nome="ana", protocolo=self.denuncia.protocolo).exists())

    def test_analista_altera_status(self):
        criar_analista()
        self.client.login(username="ana", password="senha-forte-123")
        self.client.post(self.url_detalhe, {"status": "em_tratamento", "mensagem_publica": "Em andamento", "nota_interna": ""})
        self.denuncia.refresh_from_db()
        self.assertEqual(self.denuncia.status, "em_tratamento")
        self.assertTrue(LogAuditoria.objects.filter(acao="alterar_status", detalhe__contains="em_tratamento").exists())

    def test_so_superusuario_ve_a_auditoria(self):
        criar_analista()
        self.client.login(username="ana", password="senha-forte-123")
        self.assertEqual(self.client.get(reverse("auditoria")).status_code, 403)

    def test_login_e_login_falho_ficam_registrados(self):
        criar_analista()
        self.client.login(username="ana", password="errada")
        self.client.login(username="ana", password="senha-forte-123")
        self.assertTrue(LogAuditoria.objects.filter(acao="login_falha").exists())
        self.assertTrue(LogAuditoria.objects.filter(acao="login", usuario_nome="ana").exists())


@SENHA_RAPIDA
class AuditoriaImutavelTests(BaseTeste):
    def test_log_nao_pode_ser_alterado_nem_apagado(self):
        log = LogAuditoria.objects.create(acao="login", usuario_nome="x")
        log.detalhe = "adulterado"
        with self.assertRaises(PermissionError):
            log.save()
        with self.assertRaises(PermissionError):
            log.delete()


@SENHA_RAPIDA
class RetencaoTests(BaseTeste):
    def test_elimina_so_denuncias_encerradas_e_antigas(self):
        antiga, _ = services.criar_denuncia(**DADOS)
        recente, _ = services.criar_denuncia(**DADOS)
        aberta_antiga, _ = services.criar_denuncia(**DADOS)
        velho = timezone.now() - timedelta(days=800)
        Denuncia.objects.filter(pk=antiga.pk).update(status="concluida", atualizado_em=velho)
        Denuncia.objects.filter(pk=recente.pk).update(status="concluida")
        Denuncia.objects.filter(pk=aberta_antiga.pk).update(atualizado_em=velho)  # ainda "recebida"

        call_command("purgar_denuncias_antigas", "--simular", stdout=StringIO())
        self.assertEqual(Denuncia.objects.count(), 3)  # simulação não apaga nada

        call_command("purgar_denuncias_antigas", stdout=StringIO())
        self.assertEqual(set(Denuncia.objects.values_list("pk", flat=True)), {recente.pk, aberta_antiga.pk})
        self.assertTrue(LogAuditoria.objects.filter(acao="eliminar", protocolo=antiga.protocolo).exists())


@SENHA_RAPIDA
class ApiTests(BaseTeste):
    def test_fluxo_publico_da_api(self):
        api = APIClient()
        criada = api.post("/api/denuncias/", {**DADOS, "anonima": True}, format="json")
        self.assertEqual(criada.status_code, 201)
        corpo = criada.json()

        ok = api.post("/api/acompanhar/", {"protocolo": corpo["protocolo"], "senha": corpo["senha_acompanhamento"]}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["status"], "recebida")

        erro = api.post("/api/acompanhar/", {"protocolo": corpo["protocolo"], "senha": "ERRADA"}, format="json")
        self.assertEqual(erro.status_code, 404)

    def test_api_valida_consentimento(self):
        resposta = APIClient().post(
            "/api/denuncias/", {**DADOS, "anonima": False, "contato": "m@x.com", "consentimento": False}, format="json",
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("consentimento", resposta.json())

    def test_painel_da_api_exige_token_de_analista(self):
        denuncia, _ = services.criar_denuncia(**DADOS)
        api = APIClient()
        self.assertEqual(api.get("/api/painel/denuncias/").status_code, 401)

        # usuário comum não consegue token de analista
        get_user_model().objects.create_user("comum", password="senha-forte-123")
        negado = api.post("/api/token/", {"username": "comum", "password": "senha-forte-123"}, format="json")
        self.assertEqual(negado.status_code, 403)

        criar_analista()
        token = api.post("/api/token/", {"username": "ana", "password": "senha-forte-123"}, format="json").json()["token"]
        api.credentials(HTTP_AUTHORIZATION=f"Token {token}")

        lista = api.get("/api/painel/denuncias/")
        self.assertEqual(lista.status_code, 200)
        self.assertNotIn("descricao", lista.json()[0] if isinstance(lista.json(), list) else lista.json())

        detalhe = api.get(f"/api/painel/denuncias/{denuncia.protocolo}/")
        self.assertIn("planilha", detalhe.json()["descricao"])
        self.assertTrue(LogAuditoria.objects.filter(acao="ver_denuncia", detalhe="via API").exists())

        novo = api.post(f"/api/painel/denuncias/{denuncia.protocolo}/andamentos/",
                        {"status": "concluida", "mensagem_publica": "Resolvido."}, format="json")
        self.assertEqual(novo.status_code, 201)
        denuncia.refresh_from_db()
        self.assertEqual(denuncia.status, "concluida")

    def test_usuario_comum_com_token_nao_acessa_o_painel(self):
        from rest_framework.authtoken.models import Token
        usuario = get_user_model().objects.create_user("comum2", password="senha-forte-123")
        token = Token.objects.create(user=usuario)
        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(api.get("/api/painel/denuncias/").status_code, 403)
