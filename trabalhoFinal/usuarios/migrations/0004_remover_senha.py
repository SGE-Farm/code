from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("usuarios", "0003_criar_users_de_acesso"),
    ]

    operations = [
        migrations.RemoveField(model_name="usuario", name="senha"),
        migrations.AlterModelOptions(
            name="usuario",
            options={
                "default_permissions": (),
                "permissions": [
                    ("gerenciar_usuarios", "Pode gerenciar usuários"),
                    ("ajustar_estoque", "Pode ajustar o estoque"),
                    ("registrar_compra", "Pode registrar compras de fornecedores"),
                    ("cadastrar", "Pode cadastrar"),
                    ("consultar", "Pode consultar"),
                    ("inativar", "Pode inativar registros"),
                    ("consultar_caixa", "Pode consultar o caixa"),
                ],
            },
        ),
        migrations.AlterField(
            model_name="usuario",
            name="user",
            field=models.OneToOneField(
                on_delete=models.deletion.CASCADE,
                related_name="usuario",
                to=settings.AUTH_USER_MODEL,
                verbose_name="usuário de acesso",
            ),
        ),
    ]
