"""Estorna no caixa as compras e vendas canceladas antes de existir o estorno.

Até aqui, cancelar uma compra ou venda devolvia o estoque, mas o lançamento
continuava contando no caixa. Para cada operação já cancelada que tem
lançamento e ainda não tem estorno, cria o estorno com o mesmo valor e custo.
"""

from django.db import migrations
from django.utils import timezone

ESTORNOS = {"COMPRA": "ESTORNO_COMPRA", "VENDA": "ESTORNO_VENDA"}


def estornar_cancelados(apps, schema_editor):
    MovimentacaoCaixa = apps.get_model("caixa", "MovimentacaoCaixa")
    canceladas = {
        "COMPRA": apps.get_model("compras", "Compra").objects.filter(status=False).values_list("pk", flat=True),
        "VENDA": apps.get_model("vendas", "Venda").objects.filter(status=False).values_list("pk", flat=True),
    }
    agora = timezone.now()
    for origem, ids in canceladas.items():
        ja_estornados = set(
            MovimentacaoCaixa.objects.filter(origem=ESTORNOS[origem]).values_list("origem_id", flat=True)
        )
        originais = MovimentacaoCaixa.objects.filter(origem=origem, origem_id__in=list(ids)).exclude(
            origem_id__in=ja_estornados
        )
        MovimentacaoCaixa.objects.bulk_create(
            MovimentacaoCaixa(
                origem=ESTORNOS[origem],
                origem_id=mov.origem_id,
                descricao=f"Cancelamento · {mov.descricao}"[:255],
                valor=mov.valor,
                custo=mov.custo,
                data=agora,
            )
            for mov in originais
        )


def remover_estornos(apps, schema_editor):
    apps.get_model("caixa", "MovimentacaoCaixa").objects.filter(origem__in=ESTORNOS.values()).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("caixa", "0002_estorno_de_cancelamentos"),
        ("compras", "0001_initial"),
        ("vendas", "0002_venda_consumidor_final_desconto"),
    ]

    operations = [migrations.RunPython(estornar_cancelados, remover_estornos)]
