"""Cria dados de exemplo para a apresentação (analista + 4 denúncias).

Exemplo:  python manage.py popular_demo
A senha do analista de demonstração é sorteada e mostrada na tela.
"""
import secrets

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from denuncias import services
from denuncias.acesso import GRUPO_ANALISTAS
from denuncias.models import Denuncia


class Command(BaseCommand):
    help = "Cria um analista de demonstração e denúncias de exemplo."

    def handle(self, *args, **opcoes):
        User = get_user_model()
        senha_analista = secrets.token_urlsafe(10)
        usuario, criado = User.objects.get_or_create(username="analista_demo")
        usuario.set_password(senha_analista)
        usuario.save()
        usuario.groups.add(Group.objects.get(name=GRUPO_ANALISTAS))

        exemplos = [
            dict(vinculo="colaborador", tipo="vazamento", empresa="Loja Exemplo S.A. - Financeiro", anonima=True,
                 descricao="Planilha com CPF e salário de todos os funcionários foi enviada por e-mail para endereço externo."),
            dict(vinculo="parceiro", tipo="pratica", empresa="Transportadora Modelo", anonima=False,
                 nome="Pessoa de Exemplo", contato="exemplo@email.com", consentimento=True,
                 descricao="O sistema de entregas usa uma senha compartilhada por toda a equipe, sem troca há anos."),
            dict(vinculo="terceiro", tipo="suspeita", empresa="Clínica Teste", anonima=True,
                 descricao="Vi um notebook com prontuários de pacientes aberto e sem proteção em local público."),
            dict(vinculo="colaborador", tipo="pratica", empresa="Loja Exemplo S.A. - TI", anonima=True,
                 descricao="Backups do banco de clientes estão em um HD externo guardado em uma gaveta sem chave."),
        ]
        for dados in exemplos:
            denuncia, senha = services.criar_denuncia(**dados)
            self.stdout.write(f"  {denuncia.protocolo}  senha de acompanhamento: {senha}")

        primeira = Denuncia.objects.order_by("criado_em").first()
        services.registrar_andamento(
            primeira, autor=usuario, status=Denuncia.Status.EM_ANALISE,
            mensagem_publica="Sua denúncia está sendo analisada pela equipe de segurança.",
            nota_interna="Pedir ao TI o log de envio de e-mails da semana.",
        )
        self.stdout.write(self.style.SUCCESS(
            f"\nAnalista de demonstração: analista_demo\nSenha: {senha_analista}\n"
            "(use só em testes; apague esse usuário depois da apresentação)"
        ))
