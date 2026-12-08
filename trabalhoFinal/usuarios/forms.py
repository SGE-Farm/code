from django import forms
from django.contrib.auth.hashers import make_password

from core.forms import FormBase
from core.validators import normalizar_documento

from .models import Admin, Funcionario, Usuario

SENHA_TAMANHO_MINIMO = 5

# O sistema tem um único administrador (usuarios.permissions.EMAIL_ADMIN). Pela
# interface só se cadastram funcionários: não há como criar outro perfil de Admin.


def perfil_de(usuario):
    """Chave do perfil ("admin" ou "funcionario") de um usuário salvo."""
    if isinstance(usuario, Admin) or Admin.objects.filter(pk=usuario.pk).exists():
        return "admin"
    return "funcionario"


class UsuarioForm(FormBase):
    """Cadastro e edição de usuários, feitos pelo administrador.

    Todo usuário cadastrado aqui é Funcionário; o perfil não é um campo do
    formulário e não muda na edição. Na edição, a senha só é trocada se for informada.
    """

    cpf = forms.CharField(label="CPF", max_length=14, help_text="Informe o CPF, com ou sem máscara.")
    senha = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=f"Mínimo de {SENHA_TAMANHO_MINIMO} caracteres.",
    )
    confirmacao = forms.CharField(
        label="Confirme a senha",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = Usuario
        fields = ["nome", "email", "cpf"]
        labels = {"nome": "Nome", "email": "E-mail"}

    def __init__(self, *args, **kwargs):
        if kwargs.get("instance") is None:
            kwargs["instance"] = Funcionario()  # cadastro: sempre Funcionário
        super().__init__(*args, **kwargs)
        self.editando = self.instance.pk is not None
        if self.editando:
            self.fields["senha"].required = False
            self.fields["confirmacao"].required = False
            self.fields["senha"].help_text = "Deixe em branco para manter a senha atual."
            self.initial["cpf"] = self.instance.cpf

    def clean_email(self):
        email = (self.cleaned_data["email"] or "").strip().lower()
        if Usuario.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Já existe um usuário com este e-mail.")
        return email

    def clean_cpf(self):
        cpf = normalizar_documento(self.cleaned_data["cpf"])
        if Usuario.objects.filter(cpf=cpf).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Já existe um usuário com este CPF.")
        return cpf

    def clean(self):
        dados = super().clean()
        senha, confirmacao = dados.get("senha") or "", dados.get("confirmacao") or ""
        if senha or confirmacao:
            if len(senha) < SENHA_TAMANHO_MINIMO:
                self.add_error("senha", f"A senha deve ter no mínimo {SENHA_TAMANHO_MINIMO} caracteres.")
            elif senha != confirmacao:
                self.add_error("confirmacao", "As senhas não conferem.")
        return dados

    def save(self, commit=True):
        usuario = super().save(commit=False)
        if self.cleaned_data.get("senha"):
            usuario.senha = make_password(self.cleaned_data["senha"])
        if commit:
            usuario.save()
        return usuario
