"""Utilitários compartilhados pelos testes dos módulos."""

from django.urls import reverse

from usuarios.models import Admin, Funcionario

SENHA = "123456"


def criar_usuarios():
    admin = Admin.objects.create(
        nome="Admin", email="admin@teste.com", cpf="52998224725", senha=SENHA
    )
    funcionario = Funcionario.objects.create(
        nome="Funcionário", email="func@teste.com", cpf="11144477735", senha=SENHA
    )
    return admin, funcionario


def logar(client, usuario):
    resposta = client.post(
        reverse("usuarios_login"), {"email": usuario.email, "senha": SENHA}
    )
    assert resposta.status_code == 302, "Falha ao autenticar usuário de teste."

