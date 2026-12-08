from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import EmailValidator
from django.db import models

from .permissions import PERMISSOES_ADMIN, PERMISSOES_FUNCIONARIO, Permissao


class Pessoa(models.Model):
    nome = models.CharField(max_length=255)
    email = models.EmailField(validators=[EmailValidator()])
    cpf = models.CharField(max_length=11)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        self.email = (self.email or "").strip().lower()
        try:
            EmailValidator()(self.email)
        except ValidationError:
            raise ValidationError({"email": "Email inválido."})

        self.cpf = "".join(filter(str.isdigit, self.cpf))
        if not validar_cpf(self.cpf):
            raise ValidationError({"cpf": "CPF inválido."})

        # A unicidade de email vale apenas para usuários deste módulo.
        # O módulo de clientes trata o email de Cliente por conta própria.


class Usuario(Pessoa):
    senha = models.CharField(max_length=128)
    status = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["email"], name="usuarios_email_unique"),
        ]

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        self.cpf = "".join(filter(str.isdigit, self.cpf))
        if not validar_cpf(self.cpf):
            raise ValidationError({"cpf": "CPF inválido."})
        # Armazena apenas hash
        if self.senha and not self.senha.startswith(("argon2", "pbkdf2", "bcrypt", "scrypt")):
            self.senha = make_password(self.senha)
        super().save(*args, **kwargs)

    def autenticar(self, email, senha):
        if not self.status:
            return False
        if not senha or self.email.lower() != email.lower():
            return False
        return check_password(senha, self.senha)

    def alterarSenha(self, novaSenha):
        self.senha = make_password(novaSenha)
        self.save(update_fields=["senha"])

    def ativar(self):
        self.status = True
        self.save(update_fields=["status"])

    def inativar(self):
        self.status = False
        self.save(update_fields=["status"])

    def possuiPermissao(self, permissao: Permissao) -> bool:
        if not isinstance(permissao, Permissao):
            return False
        if isinstance(self, Admin):
            return permissao in PERMISSOES_ADMIN
        if isinstance(self, Funcionario):
            return permissao in PERMISSOES_FUNCIONARIO
        return False


class Funcionario(Usuario):
    """Atendente de balcão: realiza vendas e cadastros, sem acesso a compras."""


class Admin(Usuario):
    def registrarCompra(self, fornecedor, data, itens):
        """Compra junto ao fornecedor: operação exclusiva do administrador."""
        if not self.status or not self.possuiPermissao(Permissao.REGISTRAR_COMPRA):
            raise PermissionDenied
        from compras.models import Compra

        return Compra.registrarCompra(self, fornecedor, data, itens)

    def ajustarEstoque(self):
        if not self.status or not self.possuiPermissao(Permissao.AJUSTAR_ESTOQUE):
            raise PermissionDenied
        # TODO: a implementação depende do módulo de estoque.
        raise NotImplementedError

    def gerenciarUsuarios(self):
        if not self.status or not self.possuiPermissao(Permissao.GERENCIAR_USUARIOS):
            raise PermissionDenied
        # TODO: a implementação depende do módulo de gerenciamento de usuários.
        raise NotImplementedError


def validar_cpf(cpf):
    cpf = "".join(filter(str.isdigit, cpf or ""))
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False

    for posicao in (9, 10):
        soma = sum(int(digito) * peso for digito, peso in zip(cpf[:posicao], range(posicao + 1, 1, -1)))
        digito = (soma * 10) % 11
        if digito == 10:
            digito = 0
        if digito != int(cpf[posicao]):
            return False
    return True
