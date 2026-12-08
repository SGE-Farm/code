from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.cadastro_rapido import atalhos_cadastro
from core.decorators import exige_permissao
from core.listagem import paginar
from usuarios.permissions import Permissao

from .forms import CompraForm, FiltroCompraForm, ItemCompraFormSet
from .models import Compra


@require_http_methods(["GET"])
@exige_permissao(Permissao.REGISTRAR_COMPRA)
def listar(request):
    filtro = FiltroCompraForm(request.GET or None)
    compras = filtro.filtrar(
        Compra.objects.select_related("fornecedor", "usuario").prefetch_related("itens")
    )
    return render(
        request,
        "compras/listar.html",
        {"filtro": filtro, "page_obj": paginar(request, compras)},
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.REGISTRAR_COMPRA)
def registrar(request):
    form = CompraForm(request.POST or None)
    formset = ItemCompraFormSet(request.POST or None, prefix="itens")
    if request.method == "POST":
        # Valida os dois para exibir todos os erros de uma vez.
        form_valido = form.is_valid()
        if formset.is_valid() and form_valido:
            try:
                compra = Compra.registrarCompra(
                    usuario=request.usuario,
                    fornecedor=form.cleaned_data["fornecedor"],
                    data=form.cleaned_data["data"],
                    itens=formset.instancias(),
                )
            except ValidationError as erro:
                form.add_error(None, erro.messages)
            else:
                messages.success(request, f"{compra} registrada com sucesso. O estoque foi atualizado.")
                return redirect("compras:detalhar", pk=compra.pk)
        messages.error(request, "Não foi possível registrar a compra. Verifique os campos.")
    return render(
        request,
        "compras/form.html",
        {
            "form": form,
            "formset": formset,
            "atalhos_cadastro": atalhos_cadastro(request, "fornecedor", "produto"),
        },
    )


@require_http_methods(["GET"])
@exige_permissao(Permissao.REGISTRAR_COMPRA)
def detalhar(request, pk):
    compra = get_object_or_404(
        Compra.objects.select_related("fornecedor", "usuario").prefetch_related("itens__produto"),
        pk=pk,
    )
    return render(request, "compras/detalhar.html", {"compra": compra})


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.INATIVAR)
def cancelar(request, pk):
    compra = get_object_or_404(Compra, pk=pk)
    url_detalhe = reverse("compras:detalhar", args=[compra.pk])
    if not compra.status:
        messages.warning(request, f"{compra} já está cancelada.")
        return redirect(url_detalhe)
    if request.method == "POST":
        try:
            compra.cancelar()
        except ValidationError as erro:
            messages.error(request, " ".join(erro.messages))
        else:
            messages.success(request, f"{compra} cancelada com sucesso. O estoque foi ajustado.")
        return redirect(url_detalhe)
    return render(
        request,
        "core/confirmar.html",
        {
            "titulo": f"Cancelar {compra}",
            "mensagem": (
                f"Deseja cancelar a {compra} de {compra.fornecedor}? As quantidades "
                "compradas serão retiradas do estoque. Esta operação não pode ser desfeita."
            ),
            "botao": "Cancelar compra",
            "botao_classe": "btn-custom-danger",
            "url_cancelar": url_detalhe,
        },
    )
