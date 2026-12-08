from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.cadastro_rapido import atalhos_cadastro
from core.decorators import exige_permissao
from core.listagem import paginar
from produtos.models import Produto
from usuarios.permissions import Permissao

from .forms import FiltroVendaForm, ItemVendaFormSet, VendaForm
from .models import DESCONTO_CLIENTE_CADASTRADO, Venda


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def listar(request):
    filtro = FiltroVendaForm(request.GET or None)
    vendas = filtro.filtrar(
        Venda.objects.select_related("cliente", "usuario").prefetch_related("itens")
    )
    return render(
        request,
        "vendas/listar.html",
        {"filtro": filtro, "page_obj": paginar(request, vendas)},
    )


def _dados_produtos():
    """Preço e saldo dos produtos ativos, exibidos na tela ao escolher o produto."""
    return {
        str(produto.pk): {"preco": float(produto.preco_venda), "saldo": produto.quantidade_estoque}
        for produto in Produto.objects.filter(status=True)
    }


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def registrar(request):
    form = VendaForm(request.POST or None)
    formset = ItemVendaFormSet(request.POST or None, prefix="itens")
    if request.method == "POST":
        # Valida os dois para exibir todos os erros de uma vez.
        form_valido = form.is_valid()
        if formset.is_valid() and form_valido:
            try:
                venda = Venda.registrarVenda(
                    usuario=request.usuario,
                    cliente=form.cleaned_data["cliente"],
                    data=form.cleaned_data["data"],
                    itens=formset.instancias(),
                )
            except ValidationError as erro:
                form.add_error(None, erro.messages)
            else:
                messages.success(request, f"{venda} registrada com sucesso. O estoque foi atualizado.")
                return redirect("vendas:detalhar", pk=venda.pk)
        messages.error(request, "Não foi possível registrar a venda. Verifique os campos.")
    return render(
        request,
        "vendas/form.html",
        {
            "form": form,
            "formset": formset,
            "produtos_dados": _dados_produtos(),
            "percentual_desconto": DESCONTO_CLIENTE_CADASTRADO,
            "atalhos_cadastro": atalhos_cadastro(request, "cliente", "produto"),
        },
    )


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def detalhar(request, pk):
    venda = get_object_or_404(
        Venda.objects.select_related("cliente", "usuario").prefetch_related("itens__produto"),
        pk=pk,
    )
    return render(request, "vendas/detalhar.html", {"venda": venda})


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.INATIVAR)
def cancelar(request, pk):
    venda = get_object_or_404(Venda, pk=pk)
    url_detalhe = reverse("vendas:detalhar", args=[venda.pk])
    if not venda.status:
        messages.warning(request, f"{venda} já está cancelada.")
        return redirect(url_detalhe)
    if request.method == "POST":
        try:
            venda.cancelar()
        except ValidationError as erro:
            messages.error(request, " ".join(erro.messages))
        else:
            messages.success(request, f"{venda} cancelada com sucesso. O estoque foi devolvido.")
        return redirect(url_detalhe)
    return render(
        request,
        "core/confirmar.html",
        {
            "titulo": f"Cancelar {venda}",
            "mensagem": (
                f"Deseja cancelar a {venda} para {venda.nome_cliente}? As quantidades vendidas "
                "voltarão ao estoque. Esta operação não pode ser desfeita."
            ),
            "botao": "Cancelar venda",
            "botao_classe": "btn-custom-danger",
            "url_cancelar": url_detalhe,
        },
    )
