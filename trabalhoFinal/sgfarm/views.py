from datetime import date, timedelta
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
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


# Valor efetivamente faturado por item de venda, já com o desconto de cliente cadastrado.
VALOR_LIQUIDO_VENDA = ExpressionWrapper(
    F("subtotal") * (100 - F("venda__percentual_desconto")) / 100,
    output_field=DecimalField(max_digits=14, decimal_places=4),
)


def _total(itens, valor="subtotal"):
    total = itens.aggregate(total=Sum(valor))["total"] or Decimal("0.00")
    return total.quantize(Decimal("0.01"))


def _inicio_meses_atras(referencia, meses):
    ano, mes = referencia.year, referencia.month - meses
    while mes < 1:
        mes += 12
        ano -= 1
    return date(ano, mes, 1)


def _totais_por_mes(itens, campo_data, inicio, valor="subtotal"):
    linhas = (
        itens.filter(**{f"{campo_data}__gte": inicio})
        .annotate(mes=TruncMonth(campo_data))
        .values("mes")
        .annotate(total=Sum(valor))
    )
    return {linha["mes"]: linha["total"] for linha in linhas}


def _grafico_mensal(hoje, itens_venda, itens_compra=None):
    """Totais confirmados de vendas e, se informadas, compras nos últimos meses (inclui o atual)."""
    inicio = _inicio_meses_atras(hoje, MESES_NO_GRAFICO - 1)
    vendas = _totais_por_mes(itens_venda, "venda__data", inicio, VALOR_LIQUIDO_VENDA)
    compras = _totais_por_mes(itens_compra, "compra__data", inicio) if itens_compra is not None else None
    meses = [_inicio_meses_atras(hoje, n) for n in range(MESES_NO_GRAFICO - 1, -1, -1)]
    dados = {
        "rotulos": [f"{MESES[m.month - 1]}/{m.year % 100:02d}" for m in meses],
        "vendas": [round(float(vendas.get(m, 0)), 2) for m in meses],
    }
    if compras is not None:
        dados["compras"] = [float(compras.get(m, 0)) for m in meses]
    dados["vazio"] = not any(dados["vendas"]) and not any(dados.get("compras", []))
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


def _ultimas_movimentacoes(incluir_compras):
    """Últimas vendas e, para quem compra, compras (confirmadas ou canceladas), das mais recentes às mais antigas."""
    vendas = Venda.objects.select_related("cliente").prefetch_related("itens").order_by("-data", "-pk")
    compras = Compra.objects.select_related("fornecedor").prefetch_related("itens").order_by("-data", "-pk")
    movimentacoes = [
        {"tipo": "venda", "obj": v, "pessoa": v.nome_cliente, "total": v.calcularTotal()}
        for v in vendas[:ITENS_POR_LISTA]
    ] + [
        {"tipo": "compra", "obj": c, "pessoa": c.fornecedor.nome, "total": c.calcularTotal()}
        for c in (compras[:ITENS_POR_LISTA] if incluir_compras else [])
    ]
    movimentacoes.sort(key=lambda m: (m["obj"].data, m["obj"].pk), reverse=True)
    return movimentacoes[:ITENS_POR_LISTA]


@usuario_login_required
def dashboard(request):
    pode_comprar = tem_permissao(request, Permissao.REGISTRAR_COMPRA)
    contexto = {"pode_consultar": tem_permissao(request, Permissao.CONSULTAR), "pode_comprar": pode_comprar}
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
                "vendas_hoje_total": _total(itens_venda.filter(venda__data=hoje), VALOR_LIQUIDO_VENDA),
                "vendas_mes": Venda.objects.filter(status=True, data__gte=inicio_mes).count(),
                "vendas_mes_total": _total(itens_venda.filter(venda__data__gte=inicio_mes), VALOR_LIQUIDO_VENDA),
                "vendas_mes_anterior_total": _total(
                    itens_venda.filter(venda__data__gte=inicio_mes_anterior, venda__data__lt=inicio_mes),
                    VALOR_LIQUIDO_VENDA,
                ),
                "produtos_ativos": Produto.objects.filter(status=True).count(),
                "total_baixo": total_baixo,
                "estoque_baixo": estoque_baixo,
                "mais_vendidos": _mais_vendidos(itens_venda, hoje - timedelta(days=29)),
                "ultimas": _ultimas_movimentacoes(pode_comprar),
                "grafico": _grafico_mensal(hoje, itens_venda, itens_compra if pode_comprar else None),
            }
        )
    if tem_permissao(request, Permissao.CONSULTAR_CAIXA):
        contexto["caixa"] = MovimentacaoCaixa.resumo()
    return render(request, "index.html", contexto)


def root_redirect(request):
    if getattr(request, "usuario", None) is None:
        return redirect("usuarios_login")
    return redirect("dashboard")
