"""Cria o grupo "Analistas" (quem pode ler e tratar denúncias)."""
from django.db import migrations


def criar_grupo(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.get_or_create(name="Analistas")


def remover_grupo(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name="Analistas").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("denuncias", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(criar_grupo, remover_grupo)]
