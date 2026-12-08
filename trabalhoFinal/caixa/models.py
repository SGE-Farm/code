from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone


class MovimentacaoCaixa(models.Model):
    """Lançamento financeiro gerado por uma compra (saída) ou por uma venda (entrada).

    Os lançamentos não são editados nem excluídos, preservando o histórico.
    Os módulos de compras e vendas devem registrar o lançamento por meio de
    `registrar_compra()` e `registrar_venda()`, na mesma transação da operação.
    """

    class Origem(models.TextChoices):
        COMPRA = "COMPRA", "Compra"
        VENDA = "VENDA", "Venda"

    origem = models.CharField("origem", max_length=10, choices=Origem.choices)
    # Identificador da compra ou da venda que originou o lançamento.
    origem_id = models.PositiveBigIntegerField("identificador da origem")
    descricao = models.CharField("descrição", max_length=255)
    valor = models.DecimalField("valor", max_digits=12, decimal_places=2)
    # Custo de aquisição dos produtos vendidos (somente vendas), usado no lucro bruto.
    custo = models.DecimalField(
        "custo dos produtos vendidos", max_digits=12, decimal_places=2, default=Decimal("0")
    )
    data = models.DateTimeField("data", default=timezone.now)

    class Meta:
        ordering = ["-data", "-pk"]
        verbose_name = "movimentação de caixa"
        verbose_name_plural = "movimentações de caixa"
        constraints = [
            models.UniqueConstraint(
                fields=["origem", "origem_id"],
                name="caixa_um_lancamento_por_origem",
                violation_error_message="Esta operação já foi lançada no caixa.",
            ),
            models.CheckConstraint(
                condition=Q(valor__gt=0),
                name="caixa_valor_positivo",
                violation_error_message="O valor do lançamento deve ser maior que zero.",
            ),
            models.CheckConstraint(
                condition=Q(custo__gte=0),
                name="caixa_custo_nao_negativo",
                violation_error_message="O custo não pode ser negativo.",
            ),
            models.CheckConstraint(
                condition=Q(origem="VENDA") | Q(custo=0),
                name="caixa_custo_somente_em_vendas",
                violation_error_message="O custo dos produtos vendidos só se aplica a vendas.",
            ),
        ]

    def __str__(self):
        return f"{self.get_origem_display()} #{self.origem_id}: {self.descricao}"

    @property
    def eh_entrada(self):
        return self.origem == self.Origem.VENDA

    @property
    def lucro_bruto(self):
        return self.valor - self.custo if self.eh_entrada else None

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Lançamentos de caixa não podem ser alterados.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Lançamentos de caixa não podem ser excluídos.")

    @classmethod
    def _registrar(cls, origem, referencia, valor, custo, descricao, data):
        movimentacao = cls(
            origem=origem,
            origem_id=getattr(referencia, "pk", referencia),
            descricao=descricao or str(referencia),
            valor=valor,
            custo=custo,
            data=data or timezone.now(),
        )
        movimentacao.full_clean()
        movimentacao.save()
        return movimentacao

    @classmethod
    def registrar_compra(cls, compra, valor, descricao=None, data=None):
        """Lança a saída de uma compra junto ao fornecedor (valor total pago)."""
        return cls._registrar(cls.Origem.COMPRA, compra, valor, Decimal("0"), descricao, data)

    @classmethod
    def registrar_venda(cls, venda, valor, custo, descricao=None, data=None):
        """Lança a entrada de uma venda.

        `valor` é o total faturado e `custo` é o custo de aquisição dos produtos
        efetivamente vendidos, usado para calcular o lucro bruto.
        """
        return cls._registrar(cls.Origem.VENDA, venda, valor, custo, descricao, data)

    @classmethod
    def resumo(cls, queryset=None):
        """Indicadores do caixa para os lançamentos informados (padrão: todos)."""
        queryset = cls.objects.all() if queryset is None else queryset
        zero = Decimal("0")
        totais = queryset.aggregate(
            gasto=Sum("valor", filter=Q(origem=cls.Origem.COMPRA)),
            faturado=Sum("valor", filter=Q(origem=cls.Origem.VENDA)),
            custo=Sum("custo", filter=Q(origem=cls.Origem.VENDA)),
        )
        gasto = totais["gasto"] or zero
        faturado = totais["faturado"] or zero
        custo = totais["custo"] or zero
        lucro = faturado - custo
        return {
            "total_gasto_fornecedores": gasto,
            "total_faturado": faturado,
            "custo_produtos_vendidos": custo,
            "lucro_bruto": lucro,
            "margem_bruta": (lucro / faturado * 100) if faturado else None,
            "saldo": faturado - gasto,
        }
