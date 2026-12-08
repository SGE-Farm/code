from django.apps import AppConfig
from django.db.models.signals import post_delete, post_migrate


def sincronizar_grupos(using="default", **kwargs):
    """Cria os grupos de perfil e dá a cada um as permissões do seu conjunto.

    Roda ao final de cada `migrate`: as permissões do django.contrib.auth vêm de
    `Usuario.Meta.permissions` e os grupos espelham PERMISSOES_ADMIN e
    PERMISSOES_FUNCIONARIO (usuarios.permissions).
    """
    from django.apps import apps
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission

    from .permissions import GRUPO_ADMIN, GRUPO_FUNCIONARIO, PERMISSOES_ADMIN, PERMISSOES_FUNCIONARIO

    # Garante que as permissões já existem, mesmo se este app migrar antes do auth.
    create_permissions(apps.get_app_config("usuarios"), verbosity=0, using=using)
    for nome, conjunto in ((GRUPO_ADMIN, PERMISSOES_ADMIN), (GRUPO_FUNCIONARIO, PERMISSOES_FUNCIONARIO)):
        grupo, _ = Group.objects.using(using).get_or_create(name=nome)
        grupo.permissions.set(
            Permission.objects.using(using).filter(
                content_type__app_label="usuarios", codename__in=[p.codigo for p in conjunto]
            )
        )


def apagar_user(sender, instance, **kwargs):
    """Excluir o Usuario exclui também o login dele no django.contrib.auth."""
    from django.contrib.auth.models import User

    from .models import Usuario

    if isinstance(instance, Usuario) and instance.user_id:
        User.objects.filter(pk=instance.user_id).delete()


class UsuariosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "usuarios"

    def ready(self):
        post_migrate.connect(sincronizar_grupos, sender=self, dispatch_uid="usuarios_sincronizar_grupos")
        post_delete.connect(apagar_user, dispatch_uid="usuarios_apagar_user")
