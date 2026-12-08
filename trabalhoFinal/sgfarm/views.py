from datetime import date, timedelta
from decimal import Decimal

from django.db.models import F, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import redirect, render
from django.utils import timezone

from caixa.models import MovimentacaoCaixa
from compras.models import Compra, ItemCompra
from core.permissoes import tem_permissao
from produtos.models import Produto
from usuarios.decorators import usuario_login_required
from usuarios.permissions import Permissao
from vendas.models import ItemVenda, Venda

MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
MESES_NO_GRAFICO = 6
ITENS_POR_LISTA = 5


def _total(itens):
    return itens.aggregate(total=Sum("subtotal"))["total"] or Decimal("0.00")


def _inicio_meses_atras(referencia, meses):
    ano, mes = referencia.year, referencia.month - meses
    while mes < 1:
        mes += 12
        ano -= 1
    return date(ano, mes, 1)


def _totais_por_mes(itens, campo_data, inicio):
    linhas = (
        itens.filter(**{f"{campo_data}__gte": inicio})
        .annotate(mes=TruncMonth(campo_data))
        .values("mes")
        .annotate(total=Sum("subtotal"))
    )
    return {linha["mes"]: linha["total"] for linha in linhas}


def _grafico_mensal(hoje, itens_venda, itens_compra):
    """Totais confirmados de vendas e compras nos últimos meses (inclui o atual)."""
    inicio = _inicio_meses_atras(hoje, MESES_NO_GRAFICO - 1)
    vendas = _totais_por_mes(itens_venda, "venda__data", inicio)
    compras = _totais_por_mes(itens_compra, "compra__data", inicio)
    meses = [_inicio_meses_atras(hoje, n) for n in range(MESES_NO_GRAFICO - 1, -1, -1)]
    dados = {
        "rotulos": [f"{MESES[m.month - 1]}/{m.year % 100:02d}" for m in meses],
        "vendas": [float(vendas.get(m, 0)) for m in meses],
        "compras": [float(compras.get(m, 0)) for m in meses],
    }
    dados["vazio"] = not any(dados["vendas"]) and not any(dados["compras"])
    return dados


def _mais_vendidos(itens_venda, desde):
    ranking = list(
        itens_venda.filter(venda__data__gte=desde)
        .values("produto_id", "produto__nome")
        .annotate(quantidade=Sum("quantidade"))
        .order_by("-quantidade", "produto__nome")[:ITENS_POR_LISTA]
    )
    maior = ranking[0]["quantidade"] if ranking else 0
    for linha in ranking:
        linha["percentual"] = round(linha["quantidade"] * 100 / maior)
    return ranking


def _estoque_baixo():
    produtos = Produto.objects.filter(status=True, quantidade_estoque__lte=F("estoque_minimo"))
    lista = list(produtos.order_by(F("quantidade_estoque") - F("estoque_minimo"), "nome")[:ITENS_POR_LISTA])
    for produto in lista:
        minimo = produto.estoque_minimo
        produto.percentual = round(produto.quantidade_estoque * 100 / minimo) if minimo else 0
    return produtos.count(), lista


def _ultimas_movimentacoes():
    """Últimas compras e vendas (confirmadas ou canceladas), das mais recentes às mais antigas."""
    vendas = Venda.objects.select_related("cliente").prefetch_related("itens").order_by("-data", "-pk")
    compras = Compra.objects.select_related("fornecedor").prefetch_related("itens").order_by("-data", "-pk")
    movimentacoes = [
        {"tipo": "venda", "obj": v, "pessoa": v.cliente.nome, "total": v.calcularTotal()}
        for v in vendas[:ITENS_POR_LISTA]
    ] + [
        {"tipo": "compra", "obj": c, "pessoa": c.fornecedor.nome, "total": c.calcularTotal()}
        for c in compras[:ITENS_POR_LISTA]
    ]
    movimentacoes.sort(key=lambda m: (m["obj"].data, m["obj"].pk), reverse=True)
    return movimentacoes[:ITENS_POR_LISTA]


@usuario_login_required
def dashboard(request):
    contexto = {"pode_consultar": tem_permissao(request, Permissao.CONSULTAR)}
    if contexto["pode_consultar"]:
        hoje = timezone.localdate()
        inicio_mes = hoje.replace(day=1)
        inicio_mes_anterior = _inicio_meses_atras(hoje, 1)
        itens_venda = ItemVenda.objects.filter(venda__status=True)
        itens_compra = ItemCompra.objects.filter(compra__status=True)
        total_baixo, estoque_baixo = _estoque_baixo()
        contexto.update(
            {
                "hoje": hoje,
                "vendas_hoje": Venda.objects.filter(status=True, data=hoje).count(),
                "vendas_hoje_total": _total(itens_venda.filter(venda__data=hoje)),
                "vendas_mes": Venda.objects.filter(status=True, data__gte=inicio_mes).count(),
                "vendas_mes_total": _total(itens_venda.filter(venda__data__gte=inicio_mes)),
                "vendas_mes_anterior_total": _total(
                    itens_venda.filter(venda__data__gte=inicio_mes_anterior, venda__data__lt=inicio_mes)
                ),
                "produtos_ativos": Produto.objects.filter(status=True).count(),
                "total_baixo": total_baixo,
                "estoque_baixo": estoque_baixo,
                "mais_vendidos": _mais_vendidos(itens_venda, hoje - timedelta(days=29)),
                "ultimas": _ultimas_movimentacoes(),
                "grafico": _grafico_mensal(hoje, itens_venda, itens_compra),
            }
        )
    if tem_permissao(request, Permissao.CONSULTAR_CAIXA):
        contexto["caixa"] = MovimentacaoCaixa.resumo()
    return render(request, "index.html", contexto)


def root_redirect(request):
    if getattr(request, "usuario", None) is None:
        return redirect("usuarios_login")
    return redirect("dashboard")
