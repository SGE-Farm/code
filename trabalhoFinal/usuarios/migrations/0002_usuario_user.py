from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("usuarios", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Primeiro opcional, para os usuários existentes; a 0004 torna obrigatório.
        migrations.AddField(
            model_name="usuario",
            name="user",
            field=models.OneToOneField(
                null=True,
                on_delete=models.deletion.CASCADE,
                related_name="usuario",
                to=settings.AUTH_USER_MODEL,
                verbose_name="usuário de acesso",
            ),
        ),
    ]
