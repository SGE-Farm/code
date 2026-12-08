from decimal import Decimal as D

from django.test import TestCase
from django.urls import reverse

from clientes.tests import criar_cliente
from compras.models import Compra, ItemCompra
from core.testing import criar_usuarios, logar
from produtos.tests import criar_produto
from vendas.models import ItemVenda, Venda


class DashboardTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.url = reverse("dashboard")

    def test_sem_login_redireciona(self):
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_sem_dados_exibe_estados_vazios_e_nenhum_dado_ficticio(self):
        logar(self.client, self.admin)
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Nenhuma compra ou venda confirmada no período.")
        self.assertContains(resposta, "Nenhuma venda confirmada nos últimos 30 dias.")
        self.assertContains(resposta, "Nenhuma compra ou venda registrada.")
        self.client.logout()
        logar(self.client, self.funcionario)
        resposta = self.client.get(self.url)
        self.assertContains(resposta, "Nenhuma venda confirmada no período.")
        self.assertContains(resposta, "Nenhuma venda registrada.")
        self.assertNotContains(resposta, "/compras/")
        self.assertNotContains(resposta, "Nova compra")
        self.assertNotContains(resposta, "grafico-movimentacoes")
        for demo in ("Spotify", "$196.000", "Total Return", "Notifications", "tables-basic"):
            self.assertNotContains(resposta, demo)

    def test_indicadores_refletem_compras_e_vendas(self):
        produto = criar_produto(quantidade=0, estoque_minimo=5, preco_venda=D("10.00"))
        baixo = criar_produto(nome="Paracetamol", codigo="2", quantidade=1, estoque_minimo=3)
        Compra.registrarCompra(
            self.admin, produto.fornecedor, None,
            [ItemCompra(produto=produto, quantidade=20, valor_unitario=D("4.00"))],
        )
        Venda.registrarVenda(self.admin, criar_cliente(), None, [ItemVenda(produto=produto, quantidade=3)])
        logar(self.client, self.admin)
        resposta = self.client.get(self.url)
        contexto = resposta.context
        self.assertEqual(contexto["vendas_hoje"], 1)
        # R$ 30,00 com 5% de desconto de cliente cadastrado.
        self.assertEqual(contexto["vendas_hoje_total"], D("28.50"))
        self.assertEqual(contexto["vendas_mes_total"], D("28.50"))
        self.assertEqual(contexto["total_baixo"], 1)
        self.assertEqual([p.pk for p in contexto["estoque_baixo"]], [baixo.pk])
        self.assertEqual(contexto["mais_vendidos"][0]["quantidade"], 3)
        self.assertEqual(contexto["grafico"]["vendas"][-1], 28.5)
        self.assertEqual(contexto["grafico"]["compras"][-1], 80.0)
        self.assertEqual(len(contexto["ultimas"]), 2)
        self.assertContains(resposta, "R$ 28,50")
        self.assertContains(resposta, 'id="grafico-movimentacoes"')
        # O funcionário vê os mesmos indicadores de venda, sem nenhum dado de compras.
        self.client.logout()
        logar(self.client, self.funcionario)
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.context["vendas_hoje_total"], D("28.50"))
        self.assertNotIn("compras", resposta.context["grafico"])
        self.assertEqual([m["tipo"] for m in resposta.context["ultimas"]], ["venda"])
        self.assertNotContains(resposta, "/compras/")

    def test_venda_cancelada_nao_entra_nos_totais(self):
        produto = criar_produto(quantidade=10)
        venda = Venda.registrarVenda(self.admin, criar_cliente(), None, [ItemVenda(produto=produto, quantidade=2)])
        venda.cancelar()
        logar(self.client, self.funcionario)
        contexto = self.client.get(self.url).context
        self.assertEqual(contexto["vendas_hoje"], 0)
        self.assertEqual(contexto["vendas_hoje_total"], D("0"))

    def test_caixa_somente_para_admin(self):
        logar(self.client, self.funcionario)
        resposta = self.client.get(self.url)
        self.assertNotIn("caixa", resposta.context)
        self.assertNotContains(resposta, reverse("caixa:listar"))
        self.assertContains(resposta, "Produtos ativos")
        self.client.logout()
        logar(self.client, self.admin)
        resposta = self.client.get(self.url)
        self.assertIn("caixa", resposta.context)
        self.assertContains(resposta, "Saldo do caixa")


class NavegacaoLayoutTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()

    def test_rotas_de_demonstracao_do_template_foram_removidas(self):
        logar(self.client, self.admin)
        for url in ("/tables-basic/", "/ui-forms/", "/ui-buttons/", "/em-desenvolvimento/",
                    "/page-404/", "/index.html", "/tables-basic.html"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_atalhos_de_cadastro_respeitam_permissoes(self):
        logar(self.client, self.funcionario)
        resposta = self.client.get(reverse("produtos:listar"))
        for rota in ("vendas:registrar", "produtos:cadastrar", "clientes:cadastrar"):
            self.assertContains(resposta, reverse(rota))
        # Compras são exclusivas do Admin: nem menu, nem ação rápida.
        self.assertNotContains(resposta, reverse("compras:registrar"))
        self.assertNotContains(resposta, reverse("compras:listar"))
        self.client.logout()
        logar(self.client, self.admin)
        resposta = self.client.get(reverse("produtos:listar"))
        self.assertContains(resposta, reverse("compras:registrar"))
        self.assertContains(resposta, reverse("compras:listar"))
        self.assertContains(resposta, 'aria-current="page">Produtos')

    def test_breadcrumb_no_detalhe_aponta_para_a_listagem(self):
        produto = criar_produto()
        logar(self.client, self.funcionario)
        resposta = self.client.get(reverse("produtos:detalhar", args=[produto.pk]))
        self.assertContains(resposta, f'<a href="{reverse("produtos:listar")}">Produtos</a>')
