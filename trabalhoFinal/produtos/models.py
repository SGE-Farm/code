from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models, transaction


class Categoria(models.Model):
    nome = models.CharField(
        "nome",
        max_length=100,
        unique=True,
        error_messages={"unique": "Já existe uma categoria com este nome."},
    )
    descricao = models.TextField("descrição", blank=True)
    status = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "categoria"
        verbose_name_plural = "categorias"

    def __str__(self):
        return self.nome

    def inativar(self):
        self.status = False
        self.save(update_fields=["status"])

    def reativar(self):
        self.status = True
        self.save(update_fields=["status"])


class Produto(models.Model):
    nome = models.CharField("nome", max_length=150)
    # Texto, e não inteiro: códigos de barras podem começar com zero.
    codigo = models.CharField(
        "código",
        max_length=50,
        unique=True,
        validators=[RegexValidator(r"^\d+$", "O código deve conter somente dígitos.")],
        error_messages={"unique": "Já existe um produto com este código."},
    )
    descricao = models.TextField("descrição", blank=True)
    preco_venda = models.DecimalField(
        "preço de venda",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"), "O preço de venda deve ser maior que zero.")],
    )
    quantidade_estoque = models.IntegerField(
        "quantidade em estoque",
        default=0,
        validators=[MinValueValidator(0, "A quantidade em estoque não pode ser negativa.")],
    )
    estoque_minimo = models.IntegerField(
        "estoque mínimo",
        default=0,
        validators=[MinValueValidator(0, "O estoque mínimo não pode ser negativo.")],
    )
    categoria = models.ForeignKey(
        "produtos.Categoria",
        verbose_name="categoria",
        on_delete=models.PROTECT,
        related_name="produtos",
    )
    fornecedor = models.ForeignKey(
        "fornecedores.Fornecedor",
        verbose_name="fornecedor",
        on_delete=models.PROTECT,
        related_name="produtos",
    )
    status = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "produto"
        verbose_name_plural = "produtos"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(preco_venda__gt=0),
                name="produto_preco_venda_positivo",
                violation_error_message="O preço de venda deve ser maior que zero.",
            ),
            # RN06: o estoque nunca pode ficar negativo.
            models.CheckConstraint(
                condition=models.Q(quantidade_estoque__gte=0),
                name="produto_estoque_nao_negativo",
                violation_error_message="A quantidade em estoque não pode ser negativa.",
            ),
            models.CheckConstraint(
                condition=models.Q(estoque_minimo__gte=0),
                name="produto_estoque_minimo_nao_negativo",
                violation_error_message="O estoque mínimo não pode ser negativo.",
            ),
        ]

    def __str__(self):
        return f"{self.nome} ({self.codigo})"

    def inativar(self):
        self.status = False
        self.save(update_fields=["status"])

    def reativar(self):
        self.status = True
        self.save(update_fields=["status"])

    def adicionarEstoque(self, quantidade):
        self._movimentar_estoque(quantidade, sinal=1)

    def removerEstoque(self, quantidade):
        self._movimentar_estoque(quantidade, sinal=-1)

    def verificarEstoqueMinimo(self):
        return self.quantidade_estoque <= self.estoque_minimo

    def _movimentar_estoque(self, quantidade, sinal):
        if quantidade <= 0:
            raise ValidationError("A quantidade deve ser maior que zero.")

        with transaction.atomic():
            atual = Produto.objects.select_for_update().get(pk=self.pk)
            saldo = atual.quantidade_estoque + sinal * quantidade

            if saldo < 0:
                raise ValidationError(
                    f"Estoque insuficiente de {self.nome}: "
                    f"disponível {atual.quantidade_estoque}."
                )

            Produto.objects.filter(pk=self.pk).update(
                quantidade_estoque=saldo
            )

        self.quantidade_estoque = saldo

