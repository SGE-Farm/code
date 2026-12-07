from django import forms

from core.forms import FormBase
from core.validators import normalizar_documento

from .models import Fornecedor


class FornecedorForm(FormBase):
    # Aceita a entrada com máscara (até 18 caracteres); o model armazena sem ela.
    cnpj_cpf = forms.CharField(
        label="CNPJ/CPF",
        max_length=18,
        help_text="Informe o CNPJ ou CPF, com ou sem máscara.",
    )

    class Meta:
        model = Fornecedor
        fields = ["nome", "cnpj_cpf", "telefone", "email", "endereco"]

    def clean_cnpj_cpf(self):
        return normalizar_documento(self.cleaned_data["cnpj_cpf"])

