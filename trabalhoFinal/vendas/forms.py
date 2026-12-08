from django import forms
from django.utils import timezone

from clientes.models import Cliente
from compras.forms import BaseItensFormSet, FiltroMovimentacaoForm, campo_data, campo_quantidade
from core.forms import FormBase
from produtos.models import Produto

from .models import ItemVenda, Venda


class VendaForm(FormBase):
    data = campo_data(label="Data")

    class Meta:
        model = Venda
        fields = ["cliente", "data"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = Cliente.objects.filter(status=True)
        self.fields["cliente"].empty_label = "Selecione o cliente"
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
    campo_pessoa = "cliente"

    field_order = ["cliente", "data_inicio", "data_fim", "situacao"]
