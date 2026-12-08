from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import Sum
from django.utils import timezone

from caixa.models import MovimentacaoCaixa
from compras.models import ItemCompra

# Desconto (%) concedido nas vendas a clientes cadastrados. O cadastro é opcional:
# a venda ao consumidor final, sem cliente, é feita pelo preço cheio.
DESCONTO_CLIENTE_CADASTRADO = Decimal("5.00")
CENTAVO = Decimal("0.01")


class Venda(models.Model):
    """Venda no balcão da farmácia ao consumidor final.

    O cliente é opcional; quando informado, a venda recebe o desconto de
    cliente cadastrado. `status` é False ao criar, True ao confirmar e False se
    cancelada. Como o registro é atômico, uma venda gravada com False está
    sempre cancelada.
    """

    cliente = models.ForeignKey(
        "clientes.Cliente",
        verbose_name="cliente",
        on_delete=models.PROTECT,
        related_name="vendas",
        null=True,
        blank=True,
    )
    # O módulo de usuários não usa AUTH_USER_MODEL: o usuário do sistema é Usuario.
    usuario = models.ForeignKey(
        "usuarios.Usuario",
        verbose_name="usuário",
        on_delete=models.PROTECT,
        related_name="vendas",
    )
    data = models.DateField("data", default=timezone.localdate)
    status = models.BooleanField("confirmada", default=False)
    # Percentual vigente no registro, gravado para preservar o histórico caso a
    # política de desconto mude. O valor do desconto e o total são calculados.
    percentual_desconto = models.DecimalField(
        "desconto (%)",
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[
            MinValueValidator(Decimal("0"), "O desconto não pode ser negativo."),
            MaxValueValidator(Decimal("100"), "O desconto não pode passar de 100%."),
        ],
    )

    class Meta:
        ordering = ["-data", "-pk"]
        verbose_name = "venda"
        verbose_name_plural = "vendas"

    def __str__(self):
        return f"Venda #{self.pk}"

    @property
    def nome_cliente(self):
        return self.cliente.nome if self.cliente_id else "Consumidor final"

    def clean(self):
        super().clean()
        if self.data and self.data > timezone.localdate():
            raise ValidationError({"data": "A data da venda não pode ser futura."})
        if self._state.adding and self.cliente_id and not self.cliente.status:
            raise ValidationError({"cliente": "Não é possível vender para um cliente inativo."})

    @classmethod
    def registrarVenda(cls, usuario, cliente, data, itens):
        """Cria a venda, adiciona os itens e confirma, tudo ou nada."""
        itens = list(itens)
        if not itens:
            raise ValidationError("Informe ao menos um item na venda.")  # RN03
        with transaction.atomic():
            venda = cls(
                usuario=usuario,
                cliente=cliente,
                data=data or timezone.localdate(),
                percentual_desconto=DESCONTO_CLIENTE_CADASTRADO if cliente else Decimal("0.00"),
            )
            venda.full_clean()
            venda.save()
            venda._pendente = True
            for item in itens:
                venda.adicionarItem(item)
            venda.confirmarVenda()
        return venda

    def adicionarItem(self, item):
        if self.status:
            raise ValidationError("Não é possível adicionar itens a uma venda já confirmada.")
        if not getattr(self, "_pendente", False):
            raise ValidationError("Itens só podem ser adicionados durante o registro da venda.")
        if not item.produto.status:
            raise ValidationError(f"O produto {item.produto.nome} está inativo.")  # RN05
        if self.itens.filter(produto=item.produto).exists():
            raise ValidationError(f"O produto {item.produto.nome} foi informado mais de uma vez.")
        item.venda = self
        # O valor unitário não é digitado: é o preço de venda no momento (RN08).
        item.valor_unitario = item.produto.preco_venda
        item.full_clean()
        item.save()
        return item

    def confirmarVenda(self):
        if self.status:
            raise ValidationError("Esta venda já foi confirmada.")
        if not getattr(self, "_pendente", False):
            raise ValidationError("Uma venda cancelada não pode ser confirmada novamente.")
        itens = list(self.itens.select_related("produto"))
        if not itens:
            raise ValidationError("Informe ao menos um item na venda.")  # RN03
        with transaction.atomic():
            for item in itens:
                item.produto.removerEstoque(item.quantidade)
            self.status = True
            self.full_clean()
            self.save(update_fields=["status"])
            MovimentacaoCaixa.registrar_venda(
                self,
                valor=self.calcularTotal(),
                custo=self._custo_dos_itens(itens),
                descricao=f"{self} · {self.nome_cliente}",
            )
        self._pendente = False

    def cancelar(self):
        if not self.status:
            raise ValidationError("Esta venda já está cancelada.")
        with transaction.atomic():
            for item in self.itens.select_related("produto"):
                item.produto.adicionarEstoque(item.quantidade)
            self.status = False
            self.save(update_fields=["status"])
            # O valor recebido sai do caixa e o custo deixa de contar no lucro bruto.
            MovimentacaoCaixa.estornar(
                MovimentacaoCaixa.Origem.VENDA, self, descricao=f"Cancelamento da {self} · {self.nome_cliente}"
            )

    def calcularSubtotal(self):
        """Soma dos itens pelo preço cheio, antes do desconto."""
        return sum((item.subtotal for item in self.itens.all()), Decimal("0.00"))

    def calcularDesconto(self):
        return (self.calcularSubtotal() * self.percentual_desconto / 100).quantize(CENTAVO, rounding=ROUND_HALF_UP)

    def calcularTotal(self):
        # RN09: o total é sempre calculado, nunca digitado nem gravado.
        return self.calcularSubtotal() - self.calcularDesconto()

    @staticmethod
    def _custo_dos_itens(itens):
        """Custo de aquisição dos itens, pelo custo médio das compras confirmadas."""
        custo = Decimal("0.00")
        for item in itens:
            compras = ItemCompra.objects.filter(produto=item.produto, compra__status=True).aggregate(
                quantidade=Sum("quantidade"), valor=Sum("subtotal")
            )
            if compras["quantidade"]:
                custo += compras["valor"] / compras["quantidade"] * item.quantidade
        return custo.quantize(Decimal("0.01"))


class ItemVenda(models.Model):
    venda = models.ForeignKey(
        Venda, verbose_name="venda", on_delete=models.PROTECT, related_name="itens"
    )
    produto = models.ForeignKey(
        "produtos.Produto",
        verbose_name="produto",
        on_delete=models.PROTECT,
        related_name="itens_venda",
    )
    quantidade = models.PositiveIntegerField(
        "quantidade", validators=[MinValueValidator(1, "A quantidade deve ser no mínimo 1.")]
    )
    valor_unitario = models.DecimalField(
        "valor unitário",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"), "O valor unitário deve ser maior que zero.")],
    )
    subtotal = models.DecimalField(
        "subtotal", max_digits=12, decimal_places=2, default=Decimal("0.00"), editable=False
    )

    class Meta:
        ordering = ["pk"]
        verbose_name = "item de venda"
        verbose_name_plural = "itens de venda"
        constraints = [
            models.UniqueConstraint(
                fields=["venda", "produto"],
                name="item_venda_produto_unico",
                violation_error_message="O produto foi informado mais de uma vez na venda.",
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade__gte=1),
                name="item_venda_quantidade_positiva",
                violation_error_message="A quantidade deve ser no mínimo 1.",
            ),
            models.CheckConstraint(
                condition=models.Q(valor_unitario__gt=0),
                name="item_venda_valor_positivo",
                violation_error_message="O valor unitário deve ser maior que zero.",
            ),
        ]

    def __str__(self):
        return f"{self.quantidade} × {self.produto}"

    def calcularSubtotal(self):
        return (self.quantidade or 0) * (self.valor_unitario or Decimal("0.00"))

    def save(self, *args, **kwargs):
        self.subtotal = self.calcularSubtotal()
        super().save(*args, **kwargs)
