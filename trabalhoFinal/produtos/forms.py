from django import forms

from core.forms import FormBase

from .models import Categoria


class CategoriaForm(FormBase):
    class Meta:
        model = Categoria
        fields = ["nome", "descricao"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}
