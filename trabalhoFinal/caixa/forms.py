from django import forms

from .models import MovimentacaoCaixa


class FiltroCaixaForm(forms.Form):
    TIPOS = (
        ("", "Todas"),
        ("entradas", "Entradas"),
        ("saidas", "Saídas"),
        ("cancelamentos", "Cancelamentos"),
    )

    data_inicio = forms.DateField(
        label="De", required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control-custom"})
    )
    data_fim = forms.DateField(
        label="Até", required=False, widget=forms.DateInput(attrs={"type": "date", "class": "form-control-custom"})
    )
    tipo = forms.ChoiceField(
        label="Tipo", required=False, choices=TIPOS, widget=forms.Select(attrs={"class": "form-select-custom"})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in ("data_inicio", "data_fim"):
            self.fields[campo].error_messages["invalid"] = "Informe uma data válida."

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get("data_inicio"), dados.get("data_fim")
        if inicio and fim and inicio > fim:
            raise forms.ValidationError("A data inicial não pode ser posterior à data final.")
        return dados

    def filtrar_periodo(self, queryset):
        """Aplica o período informado (usado nos indicadores e na listagem)."""
        if not self.is_valid():
            return queryset
        if self.cleaned_data.get("data_inicio"):
            queryset = queryset.filter(data__date__gte=self.cleaned_data["data_inicio"])
        if self.cleaned_data.get("data_fim"):
            queryset = queryset.filter(data__date__lte=self.cleaned_data["data_fim"])
        return queryset

    def filtrar_tipo(self, queryset):
        tipo = self.cleaned_data.get("tipo") if self.is_valid() else ""
        if tipo == "entradas":
            return queryset.filter(origem__in=MovimentacaoCaixa.ENTRADAS)
        if tipo == "saidas":
            return queryset.filter(origem__in=MovimentacaoCaixa.SAIDAS)
        if tipo == "cancelamentos":
            return queryset.filter(origem__in=MovimentacaoCaixa.ESTORNOS.values())
        return queryset
