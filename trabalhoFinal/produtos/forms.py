from django import forms
from django.db.models import Q

from core.forms import FormBase
from fornecedores.models import Fornecedor

from .models import Categoria, Produto


class CategoriaForm(FormBase):
    class Meta:
        model = Categoria
        fields = ["nome", "descricao"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}


class ProdutoForm(FormBase):
    """Cadastro de produto: a quantidade em estoque é informada somente aqui."""

    class Meta:
        model = Produto
        fields = [
            "nome",
            "codigo",
            "descricao",
            "categoria",
            "fornecedor",
            "preco_venda",
            "quantidade_estoque",
            "estoque_minimo",
        ]
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 3}),
            "codigo": forms.TextInput(attrs={"inputmode": "numeric"}),
        }
        help_texts = {
            "codigo": "Somente dígitos (zeros à esquerda são preservados).",
            "estoque_minimo": "O produto será destacado quando o estoque for igual ou inferior a este valor.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Oferece apenas categorias e fornecedores ativos, mantendo os já
        # utilizados pelo produto em edição (mesmo que tenham sido inativados).
        instancia = self.instance
        self.fields["categoria"].queryset = Categoria.objects.filter(
            Q(status=True) | Q(pk=instancia.categoria_id)
        )
        self.fields["fornecedor"].queryset = Fornecedor.objects.filter(
            Q(status=True) | Q(pk=instancia.fornecedor_id)
        )
        for campo in ("categoria", "fornecedor"):
            self.fields[campo].error_messages["invalid_choice"] = (
                "Selecione uma opção válida e ativa."
            )
        self.fields["categoria"].empty_label = "Selecione a categoria"
        self.fields["fornecedor"].empty_label = "Selecione o fornecedor"
        self.fields["preco_venda"].widget.attrs.setdefault("min", "0.01")


class ProdutoEdicaoForm(ProdutoForm):
    """Edição de produto: após o cadastro, o estoque só muda por compras e vendas."""

    class Meta(ProdutoForm.Meta):
        fields = [f for f in ProdutoForm.Meta.fields if f != "quantidade_estoque"]

