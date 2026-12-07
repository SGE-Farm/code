from django.db.models import F
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from core.decorators import exige_permissao
from core.listagem import paginar, pesquisar
from usuarios.permissions import Permissao

from .models import Produto


@require_http_methods(["GET"])
@exige_permissao(Permissao.CONSULTAR)
def listar(request):
    produtos = Produto.objects.filter(status=True).select_related("categoria")
    produtos, termo = pesquisar(request, produtos, ["nome", "codigo"])
    somente_baixo = request.GET.get("baixo") == "1"
    if somente_baixo:
        # Estoque baixo: quantidade_estoque <= estoque_minimo (RF13).
        produtos = produtos.filter(quantidade_estoque__lte=F("estoque_minimo"))
    total_baixo = Produto.objects.filter(
        status=True, quantidade_estoque__lte=F("estoque_minimo")
    ).count()
    return render(
        request,
        "produtos/estoque/listar.html",
        {
            "page_obj": paginar(request, produtos),
            "q": termo,
            "somente_baixo": somente_baixo,
            "total_baixo": total_baixo,
        },
    )

