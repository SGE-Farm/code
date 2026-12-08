"""Gestão de usuários (CRUD), exclusiva do administrador (GERENCIAR_USUARIOS)."""

from django.contrib import messages
from django.db.models import Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from core.acoes import confirmar_acao
from core.decorators import exige_permissao
from core.listagem import SITUACOES, filtrar_situacao, paginar

from .forms import UsuarioForm, perfil_de
from .models import Admin, Funcionario, Usuario
from .permissions import Permissao


def _carregar(pk):
    """O usuário já como Admin ou Funcionário (o perfil decide as permissões)."""
    usuario = Admin.objects.filter(pk=pk).first() or Funcionario.objects.filter(pk=pk).first()
    if usuario is None:
        raise Http404("Usuário não encontrado.")
    return usuario


def _com_perfil(queryset):
    return queryset.annotate(eh_admin=Exists(Admin.objects.filter(pk=OuterRef("pk"))))


def _admins_ativos_alem_de(usuario):
    return Admin.objects.filter(status=True).exclude(pk=usuario.pk).exists()


def _bloqueio(request, usuario, acao):
    """Motivo para recusar inativar/excluir, ou None. Evita trancar o sistema."""
    if usuario.pk == request.usuario.pk:
        return f"Você não pode {acao} o seu próprio usuário."
    if isinstance(usuario, Admin) and usuario.status and not _admins_ativos_alem_de(usuario):
        return f"Não é possível {acao} o único administrador ativo do sistema."
    return None


@require_http_methods(["GET"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def listar(request):
    usuarios, situacao = filtrar_situacao(request, _com_perfil(Usuario.objects.order_by("nome")))
    termo = request.GET.get("q", "").strip()
    if termo:
        filtro = Q(nome__icontains=termo) | Q(email__icontains=termo)
        digitos = "".join(filter(str.isdigit, termo))
        if digitos:
            filtro |= Q(cpf__icontains=digitos)
        usuarios = usuarios.filter(filtro)
    return render(
        request,
        "usuarios/listar.html",
        {
            "page_obj": paginar(request, usuarios),
            "q": termo,
            "situacao": situacao,
            "situacoes": SITUACOES,
        },
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def cadastrar(request):
    form = UsuarioForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            usuario = form.save()
            messages.success(request, f"Funcionário “{usuario.nome}” cadastrado com sucesso.")
            return redirect("usuarios:detalhar", pk=usuario.pk)
        messages.error(request, "Não foi possível cadastrar o usuário. Verifique os campos.")
    return render(request, "usuarios/form.html", {"form": form, "titulo": "Novo funcionário"})


@require_http_methods(["GET"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def detalhar(request, pk):
    usuario = _carregar(pk)
    return render(
        request,
        "usuarios/detalhar.html",
        {
            "obj": usuario,
            "eh_admin": perfil_de(usuario) == "admin",
            "eu": usuario.pk == request.usuario.pk,
            "total_vendas": usuario.vendas.count(),
            "total_compras": usuario.compras.count(),
            "vendas": usuario.vendas.select_related("cliente").prefetch_related("itens")[:10],
        },
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def editar(request, pk):
    usuario = _carregar(pk)
    form = UsuarioForm(request.POST or None, instance=usuario)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, f"Usuário “{usuario.nome}” atualizado com sucesso.")
            return redirect("usuarios:detalhar", pk=usuario.pk)
        messages.error(request, "Não foi possível salvar o usuário. Verifique os campos.")
    return render(
        request,
        "usuarios/form.html",
        {"form": form, "titulo": f"Editar usuário: {usuario.nome}", "obj": usuario, "eh_admin": perfil_de(usuario) == "admin"},
    )


class _AdaptadorAcoes:
    """Expõe o usuário com os nomes de métodos esperados por core.acoes.confirmar_acao."""

    def __init__(self, usuario):
        self.usuario = usuario

    def __str__(self):
        return self.usuario.nome

    def inativar(self):
        self.usuario.inativar()

    def reativar(self):
        self.usuario.ativar()

    def delete(self):
        # Usuários com vendas ou compras registradas são protegidos (ProtectedError).
        self.usuario.delete()


def _acao(request, pk, acao, verbo):
    usuario = _carregar(pk)
    url_detalhe = reverse("usuarios:detalhar", args=[usuario.pk])
    motivo = _bloqueio(request, usuario, verbo) if acao in ("inativar", "excluir") else None
    if motivo:
        messages.error(request, motivo)
        return redirect(url_detalhe)
    return confirmar_acao(
        request,
        _AdaptadorAcoes(usuario),
        acao,
        nome="usuário",
        genero="o",
        url_detalhe=url_detalhe,
        url_lista="usuarios:listar",
    )


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def inativar(request, pk):
    return _acao(request, pk, "inativar", "inativar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def reativar(request, pk):
    return _acao(request, pk, "reativar", "reativar")


@require_http_methods(["GET", "POST"])
@exige_permissao(Permissao.GERENCIAR_USUARIOS)
def excluir(request, pk):
    return _acao(request, pk, "excluir", "excluir")
