from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from caixa.models import MovimentacaoCaixa


class Compra(models.Model):
    """Entrada de produtos no estoque a partir de um fornecedor.

    `status` é False ao criar, True ao confirmar e False se cancelada. Como o
    registro é atômico, uma compra gravada com False está sempre cancelada.
    """

    fornecedor = models.ForeignKey(
        "fornecedores.Fornecedor",
        verbose_name="fornecedor",
        on_delete=models.PROTECT,
        related_name="compras",
    )
    # O módulo de usuários não usa AUTH_USER_MODEL: o usuário do sistema é Usuario.
    usuario = models.ForeignKey(
        "usuarios.Usuario",
        verbose_name="usuário",
        on_delete=models.PROTECT,
        related_name="compras",
    )
    data = models.DateField("data", default=timezone.localdate)
    status = models.BooleanField("confirmada", default=False)

    class Meta:
        ordering = ["-data", "-pk"]
        verbose_name = "compra"
        verbose_name_plural = "compras"

    def __str__(self):
        return f"Compra #{self.pk}"

    def clean(self):
        super().clean()
        if self.data and self.data > timezone.localdate():
            raise ValidationError({"data": "A data da compra não pode ser futura."})
        if self._state.adding and self.usuario_id and not self.usuario_pode_comprar(self.usuario_id):
            raise ValidationError({"usuario": "Somente administradores ativos podem registrar compras."})
        if self._state.adding and self.fornecedor_id and not self.fornecedor.status:
            raise ValidationError({"fornecedor": "Não é possível comprar de um fornecedor inativo."})

    @staticmethod
    def usuario_pode_comprar(usuario_id):
        """Regra de domínio: só o Admin ativo compra de fornecedores.

        Além da permissão (django.contrib.auth), exige o perfil Admin.
        """
        from usuarios.models import Admin
        from usuarios.permissions import Permissao

        admin = Admin.objects.select_related("user").filter(pk=usuario_id, status=True).first()
        return admin is not None and admin.possuiPermissao(Permissao.REGISTRAR_COMPRA)

    @classmethod
    def registrarCompra(cls, usuario, fornecedor, data, itens):
        """Cria a compra, adiciona os itens e confirma, tudo ou nada."""
        itens = list(itens)
        if not itens:
            raise ValidationError("Informe ao menos um item na compra.")  # RN03
        with transaction.atomic():
            compra = cls(usuario=usuario, fornecedor=fornecedor, data=data or timezone.localdate())
            compra.full_clean()
            compra.save()
            compra._pendente = True
            for item in itens:
                compra.adicionarItem(item)
            compra.confirmarCompra()
        return compra

    def adicionarItem(self, item):
        if self.status:
            raise ValidationError("Não é possível adicionar itens a uma compra já confirmada.")
        if not getattr(self, "_pendente", False):
            raise ValidationError("Itens só podem ser adicionados durante o registro da compra.")
        if not item.produto.status:
            raise ValidationError(f"O produto {item.produto.nome} está inativo.")  # RN05
        if self.itens.filter(produto=item.produto).exists():
            raise ValidationError(f"O produto {item.produto.nome} foi informado mais de uma vez.")
        item.compra = self
        item.full_clean()
        item.save()
        return item

    def confirmarCompra(self):
        if self.status:
            raise ValidationError("Esta compra já foi confirmada.")
        if not getattr(self, "_pendente", False):
            raise ValidationError("Uma compra cancelada não pode ser confirmada novamente.")
        itens = list(self.itens.select_related("produto"))
        if not itens:
            raise ValidationError("Informe ao menos um item na compra.")  # RN03
        with transaction.atomic():
            for item in itens:
                item.produto.adicionarEstoque(item.quantidade)  # RN04
            self.status = True
            self.full_clean()
            self.save(update_fields=["status"])
            MovimentacaoCaixa.registrar_compra(
                self, valor=self.calcularTotal(), descricao=f"{self} · {self.fornecedor}"
            )
        self._pendente = False

    def cancelar(self):
        if not self.status:
            raise ValidationError("Esta compra já está cancelada.")
        try:
            with transaction.atomic():
                for item in self.itens.select_related("produto"):
                    item.produto.removerEstoque(item.quantidade)
                self.status = False
                self.save(update_fields=["status"])
                # O valor pago volta ao caixa (estorno do lançamento da compra).
                MovimentacaoCaixa.estornar(
                    MovimentacaoCaixa.Origem.COMPRA, self, descricao=f"Cancelamento da {self} · {self.fornecedor}"
                )
        except ValidationError as erro:
            raise ValidationError(
                "Não é possível cancelar a compra: parte dos produtos já foi vendida. "
                + " ".join(erro.messages)
            )

    def calcularTotal(self):
        # RN09: o total é sempre calculado, nunca digitado nem gravado.
        return sum((item.subtotal for item in self.itens.all()), Decimal("0.00"))


class ItemCompra(models.Model):
    compra = models.ForeignKey(
        Compra, verbose_name="compra", on_delete=models.PROTECT, related_name="itens"
    )
    produto = models.ForeignKey(
        "produtos.Produto",
        verbose_name="produto",
        on_delete=models.PROTECT,
        related_name="itens_compra",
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
        verbose_name = "item de compra"
        verbose_name_plural = "itens de compra"
        constraints = [
            models.UniqueConstraint(
                fields=["compra", "produto"],
                name="item_compra_produto_unico",
                violation_error_message="O produto foi informado mais de uma vez na compra.",
            ),
            models.CheckConstraint(
                condition=models.Q(quantidade__gte=1),
                name="item_compra_quantidade_positiva",
                violation_error_message="A quantidade deve ser no mínimo 1.",
            ),
            models.CheckConstraint(
                condition=models.Q(valor_unitario__gt=0),
                name="item_compra_valor_positivo",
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
