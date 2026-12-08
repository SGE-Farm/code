from django import forms
from django.utils import timezone

from clientes.models import Cliente
from compras.forms import BaseItensFormSet, FiltroMovimentacaoForm, campo_data, campo_quantidade
from core.forms import FormBase
from produtos.models import Produto

from .models import DESCONTO_CLIENTE_CADASTRADO, ItemVenda, Venda


class VendaForm(FormBase):
    data = campo_data(label="Data")

    class Meta:
        model = Venda
        fields = ["cliente", "data"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = Cliente.objects.filter(status=True)
        self.fields["cliente"].required = False
        self.fields["cliente"].empty_label = "Consumidor final (sem cadastro)"
        self.fields["cliente"].help_text = (
            f"Opcional. Clientes cadastrados recebem {DESCONTO_CLIENTE_CADASTRADO:.0f}% de desconto."
        )
        self.fields["cliente"].error_messages["invalid_choice"] = "Selecione um cliente ativo."
        self.fields["data"].initial = timezone.localdate
        self.fields["data"].widget.attrs["max"] = timezone.localdate().isoformat()


class ItemVendaForm(FormBase):
    """Item da venda: o valor unitário não é digitado, vem do preço do produto."""

    quantidade = campo_quantidade()

    class Meta:
        model = ItemVenda
        fields = ["produto", "quantidade"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["produto"].queryset = Produto.objects.filter(status=True)
        self.fields["produto"].empty_label = "Selecione o produto"
        self.fields["produto"].error_messages["invalid_choice"] = "Selecione um produto ativo."


ItemVendaFormSet = forms.formset_factory(
    ItemVendaForm,
    formset=BaseItensFormSet,
    min_num=1,
    validate_min=True,
    extra=0,
    can_delete=True,
)


class FiltroVendaForm(FiltroMovimentacaoForm):
    cliente = forms.ModelChoiceField(
        label="Cliente",
        queryset=Cliente.objects.all(),
        required=False,
        empty_label="Todos",
        widget=forms.Select(attrs={"class": "form-select-custom"}),
    )
    TIPOS = (
        ("", "Todas"),
        ("cadastrados", "Clientes cadastrados"),
        ("consumidor", "Consumidor final"),
    )
    tipo = forms.ChoiceField(
        label="Venda para",
        choices=TIPOS,
        required=False,
        widget=forms.Select(attrs={"class": "form-select-custom"}),
    )
    campo_pessoa = "cliente"

    field_order = ["tipo", "cliente", "data_inicio", "data_fim", "situacao"]

    def filtrar(self, queryset):
        queryset = super().filtrar(queryset)
        tipo = self.cleaned_data.get("tipo") if self.is_bound and self.is_valid() else ""
        if tipo == "cadastrados":
            queryset = queryset.filter(cliente__isnull=False)
        elif tipo == "consumidor":
            queryset = queryset.filter(cliente__isnull=True)
        return queryset
