from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.acoes import confirmar_acao
from core.cadastro_rapido import redirecionar_apos_cadastro
from core.decorators import exige_permissao
from core.listagem import SITUACOES, filtrar_situacao, paginar, pesquisar
from usuarios.permissions import Permissao

from .forms import CategoriaForm
from .models import Categoria


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def listar(request):
    categorias, situacao = filtrar_situacao(request, Categoria.objects.all())
    categorias, termo = pesquisar(request, categorias, ["nome"])
    return render(
        request,
        "produtos/categorias/listar.html",
        {
            "page_obj": paginar(request, categorias),
            "q": termo,
            "situacao": situacao,
            "situacoes": SITUACOES,
        },
    )


def _salvar(request, form, mensagem):
    try:
        categoria = form.save()
    except ValidationError as erro:
        form.add_error(None, erro.messages)
        return None
    messages.success(request, mensagem.format(categoria))
    # No cadastro rápido (?next=), volta para a tela de origem com o registro criado.
    return redirecionar_apos_cadastro(request, categoria, "categorias:detalhar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def cadastrar(request):
    form = CategoriaForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            resposta = _salvar(request, form, "Categoria “{}” cadastrada com sucesso.")
            if resposta:
                return resposta
        messages.error(request, "Não foi possível cadastrar a categoria. Verifique os campos.")
    return render(
        request, "produtos/categorias/form.html", {"form": form, "titulo": "Nova categoria"}
    )


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def detalhar(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    produtos = categoria.produtos.select_related("fornecedor")
    return render(
        request,
        "produtos/categorias/detalhar.html",
        {"categoria": categoria, "produtos": produtos},
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def editar(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    form = CategoriaForm(request.POST or None, instance=categoria)
    if request.method == "POST":
        if form.is_valid():
            resposta = _salvar(request, form, "Categoria “{}” atualizada com sucesso.")
            if resposta:
                return resposta
        messages.error(request, "Não foi possível salvar a categoria. Verifique os campos.")
    return render(
        request,
        "produtos/categorias/form.html",
        {"form": form, "titulo": f"Editar categoria: {categoria}", "categoria": categoria},
    )


def _acao(request, pk, acao):
    categoria = get_object_or_404(Categoria, pk=pk)
    return confirmar_acao(
        request,
        categoria,
        acao,
        nome="categoria",
        genero="a",
        url_detalhe=reverse("categorias:detalhar", args=[categoria.pk]),
        url_lista="categorias:listar",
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

