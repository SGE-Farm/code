from datetime import timedelta
from decimal import Decimal as D

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from caixa.models import MovimentacaoCaixa
from core.testing import criar_usuarios
from produtos.tests import criar_produto

from .models import Compra, ItemCompra


def item(produto, quantidade, valor):
    return ItemCompra(produto=produto, quantidade=quantidade, valor_unitario=D(valor))


class RegistrarCompraTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.dipirona = criar_produto(quantidade=0)
        self.fornecedor = self.dipirona.fornecedor
        self.paracetamol = criar_produto(quantidade=5, nome="Paracetamol", codigo="0789100000002")

    def registrar(self, itens, **extra):
        dados = {"usuario": self.admin, "fornecedor": self.fornecedor, "data": None, "itens": itens}
        dados.update(extra)
        return Compra.registrarCompra(**dados)

    def test_funcionario_nao_registra_compra(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registrar([item(self.dipirona, 10, "2.50")], usuario=self.funcionario)
        self.assertIn("usuario", ctx.exception.message_dict)
        self.assertFalse(Compra.objects.exists())
        self.dipirona.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 0)

    def test_admin_inativo_nao_registra_compra(self):
        self.admin.inativar()
        with self.assertRaises(ValidationError):
            self.registrar([item(self.dipirona, 10, "2.50")])
        self.assertFalse(Compra.objects.exists())

    def test_metodo_de_usuario_registrar_compra(self):
        compra = self.admin.registrarCompra(self.fornecedor, None, [item(self.dipirona, 2, "1.00")])
        self.assertEqual(compra.usuario.pk, self.admin.pk)
        self.assertFalse(hasattr(self.funcionario, "registrarCompra"))
        self.admin.status = False
        with self.assertRaises(PermissionDenied):
            self.admin.registrarCompra(self.fornecedor, None, [item(self.dipirona, 2, "1.00")])

    def test_total_e_estoques_somados(self):
        compra = self.registrar([item(self.dipirona, 10, "2.50"), item(self.paracetamol, 4, "1.25")])
        self.assertTrue(compra.status)
        self.assertEqual(compra.calcularTotal(), D("30.00"))
        self.assertEqual([i.subtotal for i in compra.itens.all()], [D("25.00"), D("5.00")])
        self.dipirona.refresh_from_db()
        self.paracetamol.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 10)
        self.assertEqual(self.paracetamol.quantidade_estoque, 9)
        self.assertEqual(compra.data, timezone.localdate())

    def test_compra_lancada_no_caixa(self):
        compra = self.registrar([item(self.dipirona, 10, "2.50")])
        lancamento = MovimentacaoCaixa.objects.get()
        self.assertEqual(lancamento.origem, MovimentacaoCaixa.Origem.COMPRA)
        self.assertEqual(lancamento.origem_id, compra.pk)
        self.assertEqual(lancamento.valor, D("25.00"))

    def assertNadaGravado(self):
        self.assertFalse(Compra.objects.exists())
        self.assertFalse(ItemCompra.objects.exists())
        self.assertFalse(MovimentacaoCaixa.objects.exists())
        self.dipirona.refresh_from_db()
        self.paracetamol.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 0)
        self.assertEqual(self.paracetamol.quantidade_estoque, 5)

    def test_sem_itens_nada_e_gravado(self):
        with self.assertRaises(ValidationError):
            self.registrar([])
        self.assertNadaGravado()

    def test_produto_inativo_nada_e_gravado(self):
        self.paracetamol.inativar()
        with self.assertRaisesMessage(ValidationError, "está inativo"):
            self.registrar([item(self.dipirona, 10, "2.50"), item(self.paracetamol, 4, "1.25")])
        self.assertNadaGravado()

    def test_produto_repetido_e_recusado(self):
        with self.assertRaisesMessage(ValidationError, "mais de uma vez"):
            self.registrar([item(self.dipirona, 1, "2.50"), item(self.dipirona, 2, "2.50")])
        self.assertNadaGravado()

    def test_fornecedor_inativo_e_recusado(self):
        self.fornecedor.inativar()
        with self.assertRaises(ValidationError) as ctx:
            self.registrar([item(self.dipirona, 1, "2.50")])
        self.assertIn("fornecedor", ctx.exception.message_dict)
        self.assertNadaGravado()

    def test_data_futura_e_recusada(self):
        amanha = timezone.localdate() + timedelta(days=1)
        with self.assertRaises(ValidationError) as ctx:
            self.registrar([item(self.dipirona, 1, "2.50")], data=amanha)
        self.assertIn("data", ctx.exception.message_dict)
        self.assertNadaGravado()

    def test_quantidade_e_valor_invalidos_sao_recusados(self):
        for quantidade, valor in ((0, "2.50"), (1, "0")):
            with self.assertRaises(ValidationError):
                self.registrar([item(self.dipirona, quantidade, valor)])
        self.assertNadaGravado()

    def test_compra_confirmada_nao_aceita_itens_nem_nova_confirmacao(self):
        compra = self.registrar([item(self.dipirona, 1, "2.50")])
        with self.assertRaises(ValidationError):
            compra.adicionarItem(item(self.paracetamol, 1, "1.00"))
        with self.assertRaises(ValidationError):
            compra.confirmarCompra()
        compra = Compra.objects.get(pk=compra.pk)
        with self.assertRaises(ValidationError):
            compra.confirmarCompra()
        self.assertEqual(compra.itens.count(), 1)

    def test_mudar_preco_ou_inativar_produto_nao_altera_compra(self):  # RN08
        compra = self.registrar([item(self.dipirona, 10, "2.50")])
        self.dipirona.preco_venda = D("99.00")
        self.dipirona.save()
        self.dipirona.inativar()
        compra = Compra.objects.get(pk=compra.pk)
        self.assertEqual(compra.itens.get().valor_unitario, D("2.50"))
        self.assertEqual(compra.calcularTotal(), D("25.00"))
        self.assertTrue(compra.status)


class CancelarCompraTests(TestCase):
    def setUp(self):
        self.admin, _ = criar_usuarios()
        self.produto = criar_produto(quantidade=0)
        self.compra = Compra.registrarCompra(
            self.admin, self.produto.fornecedor, None, [item(self.produto, 10, "2.00")]
        )

    def test_cancelar_desfaz_estoque(self):
        self.compra.cancelar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 0)
        self.assertFalse(Compra.objects.get(pk=self.compra.pk).status)

    def test_cancelar_duas_vezes_e_recusado(self):
        self.compra.cancelar()
        with self.assertRaisesMessage(ValidationError, "já está cancelada"):
            self.compra.cancelar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 0)

    def test_cancelar_compra_ja_vendida_e_recusado(self):
        self.produto.removerEstoque(3)  # simula uma venda
        with self.assertRaisesMessage(ValidationError, "já foi vendida"):
            self.compra.cancelar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 7)
        self.assertTrue(Compra.objects.get(pk=self.compra.pk).status)

    def test_compra_cancelada_nao_pode_ser_confirmada(self):
        self.compra.cancelar()
        with self.assertRaises(ValidationError):
            Compra.objects.get(pk=self.compra.pk).confirmarCompra()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 0)
