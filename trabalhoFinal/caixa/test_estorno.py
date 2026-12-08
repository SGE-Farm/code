from decimal import Decimal as D

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from clientes.tests import criar_cliente
from compras.models import Compra, ItemCompra
from core.testing import criar_usuarios, logar
from produtos.tests import criar_produto
from vendas.models import ItemVenda, Venda

from .models import MovimentacaoCaixa

Origem = MovimentacaoCaixa.Origem


class EstornoDeCancelamentoTests(TestCase):
    """Cancelar compra ou venda estorna o lançamento no caixa."""

    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.produto = criar_produto(quantidade=0)

    def comprar(self, quantidade=10, valor="10.00"):
        return Compra.registrarCompra(
            self.admin,
            self.produto.fornecedor,
            None,
            [ItemCompra(produto=self.produto, quantidade=quantidade, valor_unitario=D(valor))],
        )

    def test_compra_de_100_cancelada_zera_o_gasto(self):
        compra = self.comprar()
        self.assertEqual(MovimentacaoCaixa.resumo()["total_gasto_fornecedores"], D("100.00"))
        compra.cancelar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 0)
        resumo = MovimentacaoCaixa.resumo()
        self.assertEqual(resumo["total_gasto_fornecedores"], D("0"))
        self.assertEqual(resumo["saldo"], D("0"))
        estorno = MovimentacaoCaixa.objects.get(origem=Origem.ESTORNO_COMPRA)
        self.assertEqual((estorno.origem_id, estorno.valor), (compra.pk, D("100.00")))
        self.assertTrue(estorno.eh_entrada)
        # O lançamento original é preservado.
        self.assertTrue(MovimentacaoCaixa.objects.filter(origem=Origem.COMPRA, origem_id=compra.pk).exists())

    def test_venda_cancelada_estorna_faturamento_custo_e_saldo(self):
        self.comprar(quantidade=10, valor="4.00")  # custo médio de R$ 4,00
        antes = MovimentacaoCaixa.resumo()
        venda = Venda.registrarVenda(
            self.funcionario, None, None, [ItemVenda(produto=self.produto, quantidade=3)]
        )
        depois_da_venda = MovimentacaoCaixa.resumo()
        self.assertEqual(depois_da_venda["total_faturado"], D("29.70"))
        self.assertEqual(depois_da_venda["custo_produtos_vendidos"], D("12.00"))
        venda.cancelar()
        resumo = MovimentacaoCaixa.resumo()
        self.assertEqual(resumo["total_faturado"], D("0"))
        self.assertEqual(resumo["custo_produtos_vendidos"], D("0"))
        self.assertEqual(resumo["lucro_bruto"], D("0"))
        self.assertEqual(resumo["saldo"], antes["saldo"])
        estorno = MovimentacaoCaixa.objects.get(origem=Origem.ESTORNO_VENDA)
        self.assertFalse(estorno.eh_entrada)
        self.assertEqual(estorno.lucro_bruto, D("-17.70"))

    def test_cancelamento_recusado_nao_estorna(self):
        compra = self.comprar()
        self.produto.removerEstoque(5)  # parte já vendida
        with self.assertRaises(ValidationError):
            compra.cancelar()
        self.assertFalse(MovimentacaoCaixa.objects.filter(origem=Origem.ESTORNO_COMPRA).exists())
        self.assertEqual(MovimentacaoCaixa.resumo()["total_gasto_fornecedores"], D("100.00"))

    def test_estorno_unico_por_operacao(self):
        compra = self.comprar()
        compra.cancelar()
        with self.assertRaises(ValidationError):
            MovimentacaoCaixa.estornar(Origem.COMPRA, compra)
        self.assertEqual(MovimentacaoCaixa.objects.filter(origem=Origem.ESTORNO_COMPRA).count(), 1)

    def test_operacao_sem_lancamento_nao_tem_o_que_estornar(self):
        self.assertIsNone(MovimentacaoCaixa.estornar(Origem.VENDA, 999))

    def test_tela_do_caixa_mostra_estorno_e_filtra_cancelamentos(self):
        compra = self.comprar()
        compra.cancelar()
        logar(self.client, self.admin)
        url = reverse("caixa:listar")
        resposta = self.client.get(url)
        self.assertContains(resposta, "Entrada · Cancelamento de compra")
        self.assertContains(resposta, "Saída · Compra")
        cancelamentos = list(self.client.get(url, {"tipo": "cancelamentos"}).context["page_obj"])
        self.assertEqual([m.origem for m in cancelamentos], [Origem.ESTORNO_COMPRA])
        entradas = list(self.client.get(url, {"tipo": "entradas"}).context["page_obj"])
        self.assertEqual([m.origem for m in entradas], [Origem.ESTORNO_COMPRA])

    def test_cancelamento_pela_tela_atualiza_o_caixa(self):
        compra = self.comprar()
        logar(self.client, self.admin)
        self.client.post(reverse("compras:cancelar", args=[compra.pk]))
        self.assertEqual(MovimentacaoCaixa.resumo()["total_gasto_fornecedores"], D("0"))
