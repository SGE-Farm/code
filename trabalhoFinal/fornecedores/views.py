from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.acoes import confirmar_acao
from core.cadastro_rapido import redirecionar_apos_cadastro
from core.decorators import exige_permissao
from core.listagem import SITUACOES, filtrar_situacao, paginar
from core.validators import normalizar_documento
from usuarios.permissions import Permissao

from .forms import FornecedorForm
from .models import Fornecedor


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def listar(request):
    fornecedores, situacao = filtrar_situacao(request, Fornecedor.objects.all())
    termo = request.GET.get("q", "").strip()
    if termo:
        filtro = Q(nome__icontains=termo)
        documento = normalizar_documento(termo)
        if documento:
            filtro |= Q(cnpj_cpf__icontains=documento)
        fornecedores = fornecedores.filter(filtro)
    return render(
        request,
        "fornecedores/listar.html",
        {
            "page_obj": paginar(request, fornecedores),
            "q": termo,
            "situacao": situacao,
            "situacoes": SITUACOES,
        },
    )


def _salvar(request, form, mensagem):
    try:
        fornecedor = form.save()
    except ValidationError as erro:
        form.add_error(None, erro.messages)
        return None
    messages.success(request, mensagem.format(fornecedor))
    # No cadastro rápido (?next=), volta para a tela de origem com o registro criado.
    return redirecionar_apos_cadastro(request, fornecedor, "fornecedores:detalhar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def cadastrar(request):
    form = FornecedorForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            resposta = _salvar(request, form, "Fornecedor “{}” cadastrado com sucesso.")
            if resposta:
                return resposta
        messages.error(request, "Não foi possível cadastrar o fornecedor. Verifique os campos.")
    return render(request, "fornecedores/form.html", {"form": form, "titulo": "Novo fornecedor"})


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def detalhar(request, pk):
    fornecedor = get_object_or_404(Fornecedor, pk=pk)
    produtos = fornecedor.produtos.select_related("categoria")
    return render(
        request,
        "fornecedores/detalhar.html",
        {"fornecedor": fornecedor, "produtos": produtos},
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def editar(request, pk):
    fornecedor = get_object_or_404(Fornecedor, pk=pk)
    form = FornecedorForm(request.POST or None, instance=fornecedor)
    if request.method == "POST":
        if form.is_valid():
            resposta = _salvar(request, form, "Fornecedor “{}” atualizado com sucesso.")
            if resposta:
                return resposta
        messages.error(request, "Não foi possível salvar o fornecedor. Verifique os campos.")
    return render(
        request,
        "fornecedores/form.html",
        {"form": form, "titulo": f"Editar fornecedor: {fornecedor}", "fornecedor": fornecedor},
    )


def _acao(request, pk, acao):
    fornecedor = get_object_or_404(Fornecedor, pk=pk)
    return confirmar_acao(
        request,
        fornecedor,
        acao,
        nome="fornecedor",
        genero="o",
        url_detalhe=reverse("fornecedores:detalhar", args=[fornecedor.pk]),
        url_lista="fornecedores:listar",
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

