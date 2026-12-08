from django import forms

from core.forms import FormBase
from core.validators import normalizar_documento

from .models import Cliente


class ClienteForm(FormBase):
    # Aceita a entrada com máscara (até 14 caracteres); o model valida e armazena sem ela.
    cpf = forms.CharField(
        label="CPF",
        max_length=14,
        help_text="Informe o CPF, com ou sem máscara.",
    )

    class Meta:
        model = Cliente
        fields = ["nome", "cpf", "email", "telefone", "endereco"]
        labels = {"nome": "Nome", "email": "E-mail"}

    def clean_cpf(self):
        return normalizar_documento(self.cleaned_data["cpf"])
