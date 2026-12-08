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
from usuarios.permissions import Permissao

from .forms import ClienteForm
from .models import Cliente


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def listar(request):
    clientes, situacao = filtrar_situacao(request, Cliente.objects.all())
    termo = request.GET.get("q", "").strip()
    if termo:
        filtro = Q(nome__icontains=termo)
        digitos = "".join(filter(str.isdigit, termo))
        if digitos:
            filtro |= Q(cpf__icontains=digitos)
        clientes = clientes.filter(filtro)
    return render(
        request,
        "clientes/listar.html",
        {
            "page_obj": paginar(request, clientes),
            "q": termo,
            "situacao": situacao,
            "situacoes": SITUACOES,
        },
    )


def _salvar(request, form, mensagem):
    try:
        cliente = form.save()
    except ValidationError as erro:
        form.add_error(None, erro.messages)
        return None
    messages.success(request, mensagem.format(cliente))
    # No cadastro rápido (?next=), volta para a tela de origem com o registro criado.
    return redirecionar_apos_cadastro(request, cliente, "clientes:detalhar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def cadastrar(request):
    form = ClienteForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            resposta = _salvar(request, form, "Cliente “{}” cadastrado com sucesso.")
            if resposta:
                return resposta
        messages.error(request, "Não foi possível cadastrar o cliente. Verifique os campos.")
    return render(request, "clientes/form.html", {"form": form, "titulo": "Novo cliente"})


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def detalhar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    vendas = cliente.vendas.select_related("usuario").prefetch_related("itens")
    return render(request, "clientes/detalhar.html", {"cliente": cliente, "vendas": vendas})


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.CADASTRAR)
def editar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    form = ClienteForm(request.POST or None, instance=cliente)
    if request.method == "POST":
        if form.is_valid():
            resposta = _salvar(request, form, "Cliente “{}” atualizado com sucesso.")
            if resposta:
                return resposta
        messages.error(request, "Não foi possível salvar o cliente. Verifique os campos.")
    return render(
        request,
        "clientes/form.html",
        {"form": form, "titulo": f"Editar cliente: {cliente}", "cliente": cliente},
    )


def _acao(request, pk, acao):
    cliente = get_object_or_404(Cliente, pk=pk)
    return confirmar_acao(
        request,
        cliente,
        acao,
        nome="cliente",
        genero="o",
        url_detalhe=reverse("clientes:detalhar", args=[cliente.pk]),
        url_lista="clientes:listar",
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
