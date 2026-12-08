"""Cria o auth.User de cada usuário existente, levando o hash da senha.

A senha já era guardada com os hashers do Django, então o hash é copiado como
está e todos continuam entrando com a mesma senha. Cada um entra no grupo do seu
perfil; as permissões dos grupos são definidas ao final do migrate (usuarios.apps).
"""

from django.db import migrations

GRUPOS = (("Admin", "Administrador"), ("Funcionario", "Funcionário"))


def criar_users(apps, schema_editor):
    User = apps.get_model("auth", "User")
    Group = apps.get_model("auth", "Group")
    Usuario = apps.get_model("usuarios", "Usuario")
    for usuario in Usuario.objects.filter(user__isnull=True):
        user = User.objects.filter(username=usuario.email[:150]).first() or User(username=usuario.email[:150])
        user.email = usuario.email
        user.first_name = usuario.nome[:150]
        user.is_active = usuario.status
        user.password = usuario.senha or "!"
        user.save()
        usuario.user = user
        usuario.save(update_fields=["user"])
    for modelo, nome in GRUPOS:
        grupo, _ = Group.objects.get_or_create(name=nome)
        ids = apps.get_model("usuarios", modelo).objects.values_list("user", flat=True)
        for user in User.objects.filter(pk__in=list(ids)):
            user.groups.add(grupo)


def devolver_senhas(apps, schema_editor):
    Usuario = apps.get_model("usuarios", "Usuario")
    for usuario in Usuario.objects.select_related("user").exclude(user__isnull=True):
        usuario.senha = usuario.user.password
        usuario.save(update_fields=["senha"])
    apps.get_model("auth", "User").objects.filter(usuario__isnull=False).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("usuarios", "0002_usuario_user"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(criar_users, devolver_senhas)]
