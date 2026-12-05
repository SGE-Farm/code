from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from usuarios.models import Admin, Funcionario


class Command(BaseCommand):
    help = "Cria ou atualiza usuários de teste para desenvolvimento."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Este comando só pode ser executado com DEBUG=True.")

        usuarios = (
            (Admin, "Admin de teste", "admin@sgfarm.com", "52998224725", True),
            (Funcionario, "Funcionário de teste", "funcionario@sgfarm.com", "11144477735", True),
            (Funcionario, "Funcionário inativo de teste", "inativo@sgfarm.com", "93541134780", False),
        )

        for modelo, nome, email, cpf, status in usuarios:
            modelo.objects.update_or_create(
                email=email,
                defaults={
                    "nome": nome,
                    "cpf": cpf,
                    "senha": "123456",
                    "status": status,
                },
            )
            self.stdout.write(f"Usuário de teste pronto: {email}")
