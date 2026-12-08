from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from usuarios.models import Admin, Funcionario
from usuarios.permissions import EMAIL_ADMIN, SENHA_ADMIN_PADRAO


class Command(BaseCommand):
    help = "Cria ou atualiza usuários de teste para desenvolvimento."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Este comando só pode ser executado com DEBUG=True.")

        usuarios = (
            # Único administrador do sistema.
            (Admin, "Admin de teste", EMAIL_ADMIN, "52998224725", True, SENHA_ADMIN_PADRAO),
            (Funcionario, "Funcionário de teste", "funcionario@sgfarm.com", "11144477735", True, "123456"),
            (Funcionario, "Funcionário inativo de teste", "inativo@sgfarm.com", "93541134780", False, "123456"),
        )

        for modelo, nome, email, cpf, status, senha in usuarios:
            modelo.objects.update_or_create(
                email=email,
                defaults={
                    "nome": nome,
                    "cpf": cpf,
                    "senha": senha,
                    "status": status,
                },
            )
            self.stdout.write(f"Usuário de teste pronto: {email}")
