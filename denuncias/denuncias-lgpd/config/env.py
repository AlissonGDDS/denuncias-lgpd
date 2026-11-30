"""Leitura do arquivo .env (segredos fora do código).

Na primeira execução, se o .env não existir, ele é criado com chaves novas.
Assim ninguém precisa copiar chave de lugar nenhum, e nenhuma chave fica
escrita no código (que iria para o GitHub).
"""
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet


def carregar_env(base_dir: Path) -> None:
    caminho = base_dir / ".env"

    if not caminho.exists():
        caminho.write_text(
            "# Criado automaticamente na primeira execucao. NAO envie para o GitHub.\n"
            "# Se perder FIELD_ENCRYPTION_KEY, os dados criptografados nao podem ser lidos.\n"
            f"DJANGO_SECRET_KEY={secrets.token_urlsafe(50)}\n"
            f"FIELD_ENCRYPTION_KEY={Fernet.generate_key().decode()}\n"
            "DJANGO_DEBUG=1\n",
            encoding="utf-8",
        )
        try:
            os.chmod(caminho, 0o600)  # só o dono do arquivo consegue ler
        except OSError:
            pass  # Windows ignora isso, sem problema

    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        # setdefault: variável já definida no servidor tem prioridade sobre o arquivo
        os.environ.setdefault(chave.strip(), valor.strip())
