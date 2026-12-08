from datetime import timedelta
from decimal import Decimal as D

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from caixa.models import MovimentacaoCaixa
from clientes.tests import criar_cliente
from compras.models import Compra, ItemCompra
from core.testing import criar_usuarios
from produtos.tests import criar_produto

from .models import ItemVenda, Venda


def item(produto, quantidade):
    return ItemVenda(produto=produto, quantidade=quantidade)


class RegistrarVendaTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.cliente = criar_cliente()
        self.dipirona = criar_produto(quantidade=10, preco_venda=D("9.90"))
        self.paracetamol = criar_produto(
            quantidade=2, nome="Paracetamol", codigo="0789100000002", preco_venda=D("5.00")
        )

    def registrar(self, itens, **extra):
        dados = {"usuario": self.funcionario, "cliente": self.cliente, "data": None, "itens": itens}
        dados.update(extra)
        return Venda.registrarVenda(**dados)

    def estoques(self):
        self.dipirona.refresh_from_db()
        self.paracetamol.refresh_from_db()
        return self.dipirona.quantidade_estoque, self.paracetamol.quantidade_estoque

    def test_venda_baixa_estoque_e_usa_preco_do_produto(self):
        venda = self.registrar([item(self.dipirona, 3), item(self.paracetamol, 2)])
        self.assertTrue(venda.status)
        self.assertEqual([i.valor_unitario for i in venda.itens.all()], [D("9.90"), D("5.00")])
        # Cliente cadastrado: 5% sobre R$ 39,70 = R$ 1,99 (arredondamento comercial).
        self.assertEqual(venda.percentual_desconto, D("5.00"))
        self.assertEqual(venda.calcularSubtotal(), D("39.70"))
        self.assertEqual(venda.calcularDesconto(), D("1.99"))
        self.assertEqual(venda.calcularTotal(), D("37.71"))
        self.assertEqual(self.estoques(), (7, 0))

    def test_consumidor_final_sem_cliente_paga_preco_cheio(self):
        venda = self.registrar([item(self.dipirona, 3), item(self.paracetamol, 2)], cliente=None)
        self.assertTrue(venda.status)
        self.assertIsNone(venda.cliente)
        self.assertEqual(venda.nome_cliente, "Consumidor final")
        self.assertEqual(venda.percentual_desconto, D("0.00"))
        self.assertEqual(venda.calcularTotal(), D("39.70"))
        lancamento = MovimentacaoCaixa.objects.get(origem=MovimentacaoCaixa.Origem.VENDA)
        self.assertEqual(lancamento.valor, D("39.70"))
        self.assertIn("Consumidor final", lancamento.descricao)

    def test_valor_unitario_informado_e_ignorado(self):
        venda = self.registrar([ItemVenda(produto=self.dipirona, quantidade=1, valor_unitario=D("0.01"))])
        self.assertEqual(venda.itens.get().valor_unitario, D("9.90"))

    def assertNadaGravado(self):
        self.assertFalse(Venda.objects.exists())
        self.assertFalse(ItemVenda.objects.exists())
        self.assertFalse(MovimentacaoCaixa.objects.exists())
        self.assertEqual(self.estoques(), (10, 2))

    def test_segundo_item_sem_saldo_nada_e_gravado(self):
        with self.assertRaisesMessage(ValidationError, "Paracetamol"):
            self.registrar([item(self.dipirona, 3), item(self.paracetamol, 3)])
        self.assertNadaGravado()

    def test_sem_itens_nada_e_gravado(self):
        with self.assertRaises(ValidationError):
            self.registrar([])
        self.assertNadaGravado()

    def test_produto_inativo_e_recusado(self):
        self.paracetamol.inativar()
        with self.assertRaisesMessage(ValidationError, "está inativo"):
            self.registrar([item(self.dipirona, 1), item(self.paracetamol, 1)])
        self.assertNadaGravado()

    def test_produto_repetido_e_recusado(self):
        with self.assertRaisesMessage(ValidationError, "mais de uma vez"):
            self.registrar([item(self.dipirona, 1), item(self.dipirona, 1)])
        self.assertNadaGravado()

    def test_cliente_inativo_e_recusado(self):
        self.cliente.inativar()
        with self.assertRaises(ValidationError) as ctx:
            self.registrar([item(self.dipirona, 1)])
        self.assertIn("cliente", ctx.exception.message_dict)
        self.assertNadaGravado()

    def test_data_futura_e_recusada(self):
        with self.assertRaises(ValidationError):
            self.registrar([item(self.dipirona, 1)], data=timezone.localdate() + timedelta(days=1))
        self.assertNadaGravado()

    def test_mudar_preco_ou_inativar_produto_nao_altera_venda(self):  # RN08
        venda = self.registrar([item(self.dipirona, 2)])
        self.dipirona.preco_venda = D("50.00")
        self.dipirona.save()
        self.dipirona.inativar()
        venda = Venda.objects.get(pk=venda.pk)
        self.assertEqual(venda.itens.get().valor_unitario, D("9.90"))
        self.assertEqual(venda.calcularTotal(), D("18.81"))  # R$ 19,80 com 5% de desconto

    def test_venda_lancada_no_caixa_com_custo_medio(self):
        Compra.registrarCompra(
            self.admin,
            self.dipirona.fornecedor,
            None,
            [ItemCompra(produto=self.dipirona, quantidade=10, valor_unitario=D("4.00"))],
        )
        venda = self.registrar([item(self.dipirona, 3)])
        lancamento = MovimentacaoCaixa.objects.get(origem=MovimentacaoCaixa.Origem.VENDA)
        self.assertEqual(lancamento.origem_id, venda.pk)
        self.assertEqual(lancamento.valor, D("28.21"))  # R$ 29,70 com 5% de desconto
        self.assertEqual(lancamento.custo, D("12.00"))


class CancelarVendaTests(TestCase):
    def setUp(self):
        _, self.funcionario = criar_usuarios()
        self.produto = criar_produto(quantidade=10)
        self.venda = Venda.registrarVenda(
            self.funcionario, criar_cliente(), None, [item(self.produto, 4)]
        )

    def test_cancelar_devolve_estoque(self):
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 6)
        self.venda.cancelar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 10)
        self.assertFalse(Venda.objects.get(pk=self.venda.pk).status)

    def test_cancelar_duas_vezes_e_recusado(self):
        self.venda.cancelar()
        with self.assertRaises(ValidationError):
            self.venda.cancelar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 10)

    def test_venda_confirmada_nao_aceita_itens(self):
        with self.assertRaises(ValidationError):
            self.venda.adicionarItem(item(self.produto, 1))
        with self.assertRaises(ValidationError):
            self.venda.confirmarVenda()
