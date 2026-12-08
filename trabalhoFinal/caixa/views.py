from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from core.decorators import exige_permissao
from core.listagem import paginar
from usuarios.permissions import Permissao

from .forms import FiltroCaixaForm
from .models import MovimentacaoCaixa


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR_CAIXA)
def listar(request):
    filtro = FiltroCaixaForm(request.GET or None)
    no_periodo = filtro.filtrar_periodo(MovimentacaoCaixa.objects.all())
    movimentacoes = filtro.filtrar_tipo(no_periodo)
    return render(
        request,
        "caixa/listar.html",
        {
            "filtro": filtro,
            "resumo": MovimentacaoCaixa.resumo(no_periodo),
            "page_obj": paginar(request, movimentacoes),
            "possui_lancamentos": MovimentacaoCaixa.objects.exists(),
        },
    )
