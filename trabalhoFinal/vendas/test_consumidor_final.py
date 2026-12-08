from decimal import Decimal as D

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clientes.tests import criar_cliente
from compras.test_telas import dados_formset
from core.testing import criar_usuarios, logar
from produtos.tests import criar_produto

from .models import ItemVenda, Venda


class VendaConsumidorFinalTelasTests(TestCase):
    """Venda no balcão: cliente opcional, com desconto apenas para cadastrados."""

    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.cliente = criar_cliente()
        self.produto = criar_produto(quantidade=10, preco_venda=D("10.00"))
        self.url = reverse("vendas:registrar")
        logar(self.client, self.funcionario)

    def post(self, **cabecalho):
        cabecalho.setdefault("data", timezone.localdate().isoformat())
        linhas = [{"produto": self.produto.pk, "quantidade": "2"}]
        return self.client.post(self.url, dados_formset("itens", linhas, **cabecalho))

    def test_tela_permite_venda_sem_cliente_e_informa_desconto(self):
        resposta = self.client.get(self.url)
        self.assertContains(resposta, "Consumidor final (sem cadastro)")
        self.assertContains(resposta, "Clientes cadastrados recebem 5% de desconto")
        self.assertContains(resposta, 'id="itens-desconto"')
        self.assertContains(resposta, 'data-desconto="5.00"')

    def test_registra_venda_sem_cliente_pelo_preco_cheio(self):
        resposta = self.post(cliente="")
        venda = Venda.objects.get()
        self.assertRedirects(resposta, reverse("vendas:detalhar", args=[venda.pk]))
        self.assertIsNone(venda.cliente)
        self.assertEqual(venda.calcularTotal(), D("20.00"))
        detalhe = self.client.get(reverse("vendas:detalhar", args=[venda.pk]))
        self.assertContains(detalhe, "Consumidor final")
        self.assertNotContains(detalhe, "Desconto de cliente cadastrado")

    def test_registra_venda_com_cliente_e_aplica_desconto(self):
        self.post(cliente=self.cliente.pk)
        venda = Venda.objects.get()
        self.assertEqual(venda.cliente, self.cliente)
        self.assertEqual(venda.calcularTotal(), D("19.00"))
        detalhe = self.client.get(reverse("vendas:detalhar", args=[venda.pk]))
        self.assertContains(detalhe, "Desconto de cliente cadastrado (5%)")
        self.assertContains(detalhe, "R$ 20,00")  # subtotal
        self.assertContains(detalhe, "−R$ 1,00")
        self.assertContains(detalhe, "R$ 19,00")

    def test_listagem_e_filtro_por_tipo_de_venda(self):
        com_cliente = Venda.registrarVenda(
            self.admin, self.cliente, None, [ItemVenda(produto=self.produto, quantidade=1)]
        )
        sem_cliente = Venda.registrarVenda(
            self.admin, None, None, [ItemVenda(produto=self.produto, quantidade=1)]
        )
        url = reverse("vendas:listar")
        resposta = self.client.get(url)
        self.assertContains(resposta, "Consumidor final")
        self.assertEqual(
            list(self.client.get(url, {"tipo": "consumidor"}).context["page_obj"]), [sem_cliente]
        )
        self.assertEqual(
            list(self.client.get(url, {"tipo": "cadastrados"}).context["page_obj"]), [com_cliente]
        )

    def test_venda_sem_cliente_aparece_no_dashboard(self):
        Venda.registrarVenda(self.admin, None, None, [ItemVenda(produto=self.produto, quantidade=1)])
        resposta = self.client.get(reverse("dashboard"))
        self.assertEqual(resposta.context["vendas_hoje_total"], D("10.00"))
        self.assertContains(resposta, "Consumidor final")
