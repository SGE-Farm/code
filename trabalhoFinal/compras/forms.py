from decimal import Decimal

from django import forms
from django.utils import timezone

from core.forms import FormBase
from fornecedores.models import Fornecedor
from produtos.models import Produto

from .models import Compra, ItemCompra

MENSAGEM_DATA_INVALIDA = "Informe uma data válida."


def campo_data(**kwargs):
    return forms.DateField(
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control-custom"}, format="%Y-%m-%d"),
        error_messages={"invalid": MENSAGEM_DATA_INVALIDA},
        **kwargs,
    )


def campo_quantidade():
    return forms.IntegerField(
        label="Quantidade",
        min_value=1,
        widget=forms.NumberInput(attrs={"min": "1", "step": "1"}),
        error_messages={
            "min_value": "A quantidade deve ser no mínimo 1.",
            "invalid": "Informe um número inteiro.",
        },
    )


class BaseItensFormSet(forms.BaseFormSet):
    """Formset de itens: ignora linhas vazias ou removidas e recusa produto repetido."""

    default_error_messages = {"too_few_forms": "Informe ao menos um item."}

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        # Qualquer linha pode ficar em branco; o mínimo de um item é validado em clean().
        kwargs["empty_permitted"] = True
        kwargs["use_required_attribute"] = False
        return kwargs

    def itens_preenchidos(self):
        return [f for f in self.forms if f.has_changed() and not self._should_delete_form(f)]

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        preenchidos = self.itens_preenchidos()
        if not preenchidos:
            raise forms.ValidationError("Informe ao menos um item.")
        vistos = set()
        for form in preenchidos:
            produto = form.cleaned_data["produto"]
            if produto in vistos:
                raise forms.ValidationError(f"O produto {produto.nome} foi informado mais de uma vez.")
            vistos.add(produto)

    def instancias(self):
        """Itens ainda não gravados, prontos para registrar a movimentação."""
        return [form.instance for form in self.itens_preenchidos()]


class CompraForm(FormBase):
    data = campo_data(label="Data")

    class Meta:
        model = Compra
        fields = ["fornecedor", "data"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fornecedor"].queryset = Fornecedor.objects.filter(status=True)
        self.fields["fornecedor"].empty_label = "Selecione o fornecedor"
        self.fields["fornecedor"].error_messages["invalid_choice"] = "Selecione um fornecedor ativo."
        self.fields["data"].initial = timezone.localdate
        self.fields["data"].widget.attrs["max"] = timezone.localdate().isoformat()


class ItemCompraForm(FormBase):
    quantidade = campo_quantidade()
    valor_unitario = forms.DecimalField(
        label="Valor unitário",
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
        error_messages={
            "min_value": "O valor unitário deve ser maior que zero.",
            "invalid": "Informe um valor válido.",
            "max_digits": "Valor muito alto.",
            "max_decimal_places": "Use no máximo duas casas decimais.",
        },
    )

    class Meta:
        model = ItemCompra
        fields = ["produto", "quantidade", "valor_unitario"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["produto"].queryset = Produto.objects.filter(status=True)
        self.fields["produto"].empty_label = "Selecione o produto"
        self.fields["produto"].error_messages["invalid_choice"] = "Selecione um produto ativo."


ItemCompraFormSet = forms.formset_factory(
    ItemCompraForm,
    formset=BaseItensFormSet,
    min_num=1,
    validate_min=True,
    extra=0,
    can_delete=True,
)


class FiltroMovimentacaoForm(forms.Form):
    """Filtros de período e situação comuns às listagens de compras e vendas."""

    SITUACOES = (
        ("confirmadas", "Confirmadas"),
        ("canceladas", "Canceladas"),
        ("todas", "Todas"),
    )

    data_inicio = campo_data(label="De", required=False)
    data_fim = campo_data(label="Até", required=False)
    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        choices=SITUACOES,
        initial="confirmadas",
        widget=forms.Select(attrs={"class": "form-select-custom"}),
    )

    # Nome do campo da pessoa relacionada (fornecedor ou cliente), definido nas subclasses.
    campo_pessoa = None

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get("data_inicio"), dados.get("data_fim")
        if inicio and fim and inicio > fim:
            raise forms.ValidationError("A data inicial não pode ser posterior à data final.")
        return dados

    def filtrar(self, queryset):
        dados = self.cleaned_data if self.is_bound and self.is_valid() else {}
        situacao = dados.get("situacao") or "confirmadas"
        if situacao == "confirmadas":
            queryset = queryset.filter(status=True)
        elif situacao == "canceladas":
            queryset = queryset.filter(status=False)
        if dados.get(self.campo_pessoa):
            queryset = queryset.filter(**{self.campo_pessoa: dados[self.campo_pessoa]})
        if dados.get("data_inicio"):
            queryset = queryset.filter(data__gte=dados["data_inicio"])
        if dados.get("data_fim"):
            queryset = queryset.filter(data__lte=dados["data_fim"])
        return queryset


class FiltroCompraForm(FiltroMovimentacaoForm):
    fornecedor = forms.ModelChoiceField(
        label="Fornecedor",
        queryset=Fornecedor.objects.all(),
        required=False,
        empty_label="Todos",
        widget=forms.Select(attrs={"class": "form-select-custom"}),
    )
    campo_pessoa = "fornecedor"

    field_order = ["fornecedor", "data_inicio", "data_fim", "situacao"]
