from django.conf import settings
from django.contrib.auth.hashers import identify_hasher
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import EmailValidator
from django.db import models, transaction

from .permissions import GRUPO_ADMIN, GRUPO_FUNCIONARIO, Permissao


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
    """Perfil do sistema ligado a um usuário do django.contrib.auth.

    O login, a sessão, a senha (`User.password`) e as permissões ficam no
    `auth.User`; aqui ficam os dados da pessoa. `save()` mantém o `User` em dia:
    o username é o e-mail, `is_active` acompanha `status` e o grupo acompanha o
    perfil (Admin ou Funcionário).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="usuario", verbose_name="usuário de acesso"
    )
    status = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["email"], name="usuarios_email_unique"),
        ]
        # Permissões do django.contrib.auth, uma para cada `Permissao`, atribuídas
        # aos grupos "Administrador" e "Funcionário" (ver usuarios.apps).
        default_permissions = ()
        permissions = [(p.codigo, p.descricao) for p in Permissao]

    # A senha é guardada somente no auth.User, como hash. Atribuir `senha` (texto
    # puro ou um hash já pronto) troca a senha no próximo save().
    @property
    def senha(self):
        if getattr(self, "_senha_nova", None) is not None:
            return self._senha_nova
        return self.user.password if self.user_id else ""

    @senha.setter
    def senha(self, valor):
        self._senha_nova = valor or None

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        self.cpf = "".join(filter(str.isdigit, self.cpf))
        if not validar_cpf(self.cpf):
            raise ValidationError({"cpf": "CPF inválido."})
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = [f for f in update_fields if f != "senha"]
        with transaction.atomic():
            self._sincronizar_user()
            super().save(*args, **kwargs)

    def _sincronizar_user(self):
        user = self.user if self.user_id else User()
        user.username = self.email[:150]
        user.email = self.email
        user.first_name = (self.nome or "")[:150]
        user.is_active = self.status
        senha = getattr(self, "_senha_nova", None)
        if senha is not None:
            try:
                identify_hasher(senha)  # já é um hash: guarda como está
                user.password = senha
            except ValueError:
                user.set_password(senha)
        elif not user.password:
            user.set_unusable_password()
        user.save()
        self.user = user
        self._senha_nova = None
        grupo = self.nome_do_grupo()
        if grupo:
            user.groups.set([Group.objects.get_or_create(name=grupo)[0]])

    def nome_do_grupo(self):
        if isinstance(self, Admin):
            return GRUPO_ADMIN
        if isinstance(self, Funcionario):
            return GRUPO_FUNCIONARIO
        return None

    def autenticar(self, email, senha):
        if not self.status or not self.user_id:
            return False
        if not senha or self.email.lower() != (email or "").strip().lower():
            return False
        return self.user.check_password(senha)

    def alterarSenha(self, novaSenha):
        self.senha = novaSenha
        self.save()

    def ativar(self):
        self.status = True
        self.save(update_fields=["status"])

    def inativar(self):
        self.status = False
        self.save(update_fields=["status"])

    def possuiPermissao(self, permissao: Permissao) -> bool:
        """Consulta as permissões do django.contrib.auth (grupos do usuário)."""
        if not isinstance(permissao, Permissao) or not self.status or not self.user_id:
            return False
        return self.user.has_perm(permissao.perm)

    @classmethod
    def do_user(cls, user):
        """Perfil (Admin ou Funcionario) do auth.User informado, ou None."""
        if user is None or not user.is_authenticated:
            return None
        return Admin.objects.filter(user=user).first() or Funcionario.objects.filter(user=user).first()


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
