"""Cria um usuário analista (quem pode ler e tratar denúncias).

Exemplo:  python manage.py criar_analista maria
"""
from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from denuncias.acesso import GRUPO_ANALISTAS


class Command(BaseCommand):
    help = "Cria um usuário do grupo Analistas."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **opcoes):
        User = get_user_model()
        username = opcoes["username"]
        if User.objects.filter(username=username).exists():
            raise CommandError(f"O usuário '{username}' já existe.")

        senha = getpass("Senha (não aparece enquanto você digita): ")
        if senha != getpass("Repita a senha: "):
            raise CommandError("As senhas não são iguais.")
        try:
            validate_password(senha)
        except ValidationError as erro:
            raise CommandError(" ".join(erro.messages))

        usuario = User.objects.create_user(username=username, password=senha)
        usuario.groups.add(Group.objects.get(name=GRUPO_ANALISTAS))
        self.stdout.write(self.style.SUCCESS(f"Analista '{username}' criado."))
