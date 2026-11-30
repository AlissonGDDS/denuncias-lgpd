"""Campo de texto que é criptografado ANTES de ir para o banco.

LGPD, princípio da Segurança (art. 6º, VII) -> criptografia em repouso.

Como funciona:
- Ao salvar:  o texto vira um "embaralhado" (Fernet/AES) usando a FIELD_ENCRYPTION_KEY.
- Ao ler:     o texto é desembaralhado automaticamente.
Quem abrir o arquivo do banco (db.sqlite3) sem a chave só enxerga texto ilegível.
"""
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models


def _fernet() -> Fernet:
    return Fernet(settings.FIELD_ENCRYPTION_KEY.encode())


class EncryptedTextField(models.TextField):
    def get_prep_value(self, value):  # Python -> banco
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return _fernet().encrypt(value.encode("utf-8")).decode("ascii")

    def from_db_value(self, value, expression, connection):  # banco -> Python
        if value is None or value == "":
            return value
        try:
            return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
        except InvalidToken:
            return "[não foi possível descriptografar: chave incorreta]"
