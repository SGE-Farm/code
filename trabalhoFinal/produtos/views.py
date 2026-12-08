from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.acoes import confirmar_acao
from core.cadastro_rapido import atalhos_cadastro, redirecionar_apos_cadastro
from core.decorators import exige_permissao
from core.listagem import SITUACOES, filtrar_situacao, paginar, pesquisar
from fornecedores.models import Fornecedor
from usuarios.permissions import Permissao

from .forms import ProdutoEdicaoForm, ProdutoForm
from .models import Categoria, Produto


def _id_filtro(request, parametro):
    valor = request.GET.get(parametro, "")
    return int(valor) if valor.isdigit() else None


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def listar(request):
    produtos = Produto.objects.select_related("categoria", "fornecedor")
    produtos, situacao = filtrar_situacao(request, produtos)
    produtos, termo = pesquisar(request, produtos, ["nome", "codigo"])
    categoria_id = _id_filtro(request, "categoria")
    if categoria_id:
        produtos = produtos.filter(categoria_id=categoria_id)
    fornecedor_id = _id_filtro(request, "fornecedor")
    if fornecedor_id:
        produtos = produtos.filter(fornecedor_id=fornecedor_id)
    return render(
        request,
        "produtos/listar.html",
        {
            "page_obj": paginar(request, produtos),
            "q": termo,
            "situacao": situacao,
            "situacoes": SITUACOES,
            "categorias": Categoria.objects.all(),
            "fornecedores": Fornecedor.objects.all(),
            "categoria_id": categoria_id,
            "fornecedor_id": fornecedor_id,
        },
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def cadastrar(request):
    form = ProdutoForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            try:
                produto = form.save()
            except ValidationError as erro:
                form.add_error(None, erro.messages)
            else:
                messages.success(request, f"Produto “{produto.nome}” cadastrado com sucesso.")
                return redirecionar_apos_cadastro(request, produto, "produtos:detalhar")
        messages.error(request, "Não foi possível cadastrar o produto. Verifique os campos.")
    return render(
        request,
        "produtos/form.html",
        {
            "form": form,
            "titulo": "Novo produto",
            "atalhos_cadastro": atalhos_cadastro(request, "categoria", "fornecedor"),
        },
    )


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def detalhar(request, pk):
    produto = get_object_or_404(
        Produto.objects.select_related("categoria", "fornecedor"), pk=pk
    )
    return render(request, "produtos/detalhar.html", {"produto": produto})


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def editar(request, pk):
    produto = get_object_or_404(Produto, pk=pk)
    form = ProdutoEdicaoForm(request.POST or None, instance=produto)
    if request.method == "POST":
        if form.is_valid():
            try:
                produto = form.save(commit=False)
                # Salva apenas os campos do formulário: o saldo de estoque nunca é sobrescrito.
                produto.save(update_fields=list(form.fields))
            except ValidationError as erro:
                form.add_error(None, erro.messages)
            else:
                messages.success(request, f"Produto “{produto.nome}” atualizado com sucesso.")
                return redirect("produtos:detalhar", pk=produto.pk)
        messages.error(request, "Não foi possível salvar o produto. Verifique os campos.")
    return render(
        request,
        "produtos/form.html",
        {"form": form, "titulo": f"Editar produto: {produto.nome}", "produto": produto},
    )


def _acao(request, pk, acao):
    produto = get_object_or_404(Produto, pk=pk)
    return confirmar_acao(
        request,
        produto,
        acao,
        nome="produto",
        genero="o",
        url_detalhe=reverse("produtos:detalhar", args=[produto.pk]),
        url_lista="produtos:listar",
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.INATIVAR)
def inativar(request, pk):
    return _acao(request, pk, "inativar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.INATIVAR)
def reativar(request, pk):
    return _acao(request, pk, "reativar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.INATIVAR)
def excluir(request, pk):
    return _acao(request, pk, "excluir")

