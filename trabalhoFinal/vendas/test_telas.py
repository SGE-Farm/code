from decimal import Decimal as D

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clientes.models import Cliente
from clientes.tests import criar_cliente
from compras.models import Compra
from compras.test_telas import dados_formset
from core.testing import criar_usuarios, logar
from produtos.tests import criar_produto

from .models import ItemVenda, Venda


class VendaTelasTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.cliente = criar_cliente()
        self.dipirona = criar_produto(quantidade=10, preco_venda=D("9.90"))
        self.paracetamol = criar_produto(
            quantidade=2, nome="Paracetamol", codigo="0789100000002", preco_venda=D("5.00")
        )
        self.url = reverse("vendas:registrar")

    def post(self, linhas, **cabecalho):
        cabecalho.setdefault("cliente", self.cliente.pk)
        cabecalho.setdefault("data", timezone.localdate().isoformat())
        return self.client.post(self.url, dados_formset("itens", linhas, **cabecalho))

    def venda(self):
        return Venda.registrarVenda(
            self.admin, self.cliente, None, [ItemVenda(produto=self.dipirona, quantidade=4)]
        )

    def test_sem_login_redireciona(self):
        venda = self.venda()
        for url in (
            reverse("vendas:listar"),
            self.url,
            reverse("vendas:detalhar", args=[venda.pk]),
            reverse("vendas:cancelar", args=[venda.pk]),
        ):
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 302, url)
            self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_registra_e_consulta_mas_nao_cancela(self):
        venda = self.venda()
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(reverse("vendas:listar")).status_code, 200)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertEqual(self.client.get(reverse("vendas:detalhar", args=[venda.pk])).status_code, 200)
        url = reverse("vendas:cancelar", args=[venda.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Venda.objects.get(pk=venda.pk).status)

    def test_tela_nao_tem_valor_unitario_e_mostra_preco_e_saldo(self):
        logar(self.client, self.funcionario)
        resposta = self.client.get(self.url)
        self.assertNotContains(resposta, "valor_unitario")
        self.assertEqual(
            resposta.context["produtos_dados"][str(self.paracetamol.pk)], {"preco": 5.0, "saldo": 2}
        )
        self.assertContains(resposta, 'id="produtos-dados"')

    def test_registrar_venda_baixa_estoque(self):
        logar(self.client, self.funcionario)
        resposta = self.post(
            [
                {"produto": self.dipirona.pk, "quantidade": "3"},
                {"produto": self.paracetamol.pk, "quantidade": "2"},
            ]
        )
        venda = Venda.objects.get()
        self.assertRedirects(resposta, reverse("vendas:detalhar", args=[venda.pk]))
        self.dipirona.refresh_from_db()
        self.paracetamol.refresh_from_db()
        self.assertEqual((self.dipirona.quantidade_estoque, self.paracetamol.quantidade_estoque), (7, 0))
        self.assertContains(self.client.get(reverse("vendas:detalhar", args=[venda.pk])), "R$ 39,70")

    def test_venda_acima_do_saldo_mostra_produto_e_mantem_dados(self):
        logar(self.client, self.funcionario)
        resposta = self.post(
            [
                {"produto": self.dipirona.pk, "quantidade": "3"},
                {"produto": self.paracetamol.pk, "quantidade": "7"},
            ]
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Estoque insuficiente de Paracetamol")
        self.assertContains(resposta, 'value="7"')
        self.assertContains(resposta, f'<option value="{self.cliente.pk}" selected>')
        self.assertContains(resposta, f'<option value="{self.paracetamol.pk}" selected>')
        self.assertFalse(Venda.objects.exists())
        self.dipirona.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 10)

    def test_somente_clientes_e_produtos_ativos(self):
        inativo = criar_cliente(nome="Cliente Inativo", cpf="11144477735", status=False)
        self.paracetamol.inativar()
        logar(self.client, self.funcionario)
        resposta = self.client.get(self.url)
        self.assertNotContains(resposta, "Cliente Inativo")
        self.assertNotContains(resposta, "Paracetamol")
        resposta = self.post([{"produto": self.dipirona.pk, "quantidade": "1"}], cliente=inativo.pk)
        self.assertContains(resposta, "Selecione um cliente ativo.")
        self.assertFalse(Venda.objects.exists())

    def test_listagem_filtra_por_cliente_periodo_e_situacao(self):
        venda = self.venda()
        outro = criar_cliente(nome="Outro", cpf="11144477735")
        logar(self.client, self.admin)
        url = reverse("vendas:listar")
        self.assertIn(venda, self.client.get(url).context["page_obj"])
        self.assertNotIn(venda, self.client.get(url, {"cliente": outro.pk}).context["page_obj"])
        self.assertNotIn(venda, self.client.get(url, {"data_fim": "2000-01-01"}).context["page_obj"])
        venda.cancelar()
        self.assertNotIn(venda, self.client.get(url).context["page_obj"])
        self.assertIn(venda, self.client.get(url, {"situacao": "todas"}).context["page_obj"])

    def test_admin_cancela_e_estoque_volta(self):
        venda = self.venda()
        logar(self.client, self.admin)
        url = reverse("vendas:cancelar", args=[venda.pk])
        self.assertContains(self.client.get(url), "Deseja cancelar")
        resposta = self.client.post(url, follow=True)
        self.assertContains(resposta, "cancelada com sucesso")
        self.dipirona.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 10)

    def test_detalhe_do_cliente_lista_vendas_e_exclusao_e_bloqueada(self):
        venda = self.venda()
        logar(self.client, self.admin)
        resposta = self.client.get(reverse("clientes:detalhar", args=[self.cliente.pk]))
        self.assertContains(resposta, reverse("vendas:detalhar", args=[venda.pk]))
        self.assertContains(resposta, "R$ 37,62")  # R$ 39,60 com 5% de desconto
        resposta = self.client.post(reverse("clientes:excluir", args=[self.cliente.pk]), follow=True)
        self.assertContains(resposta, "Inative o registro")
        self.assertTrue(Cliente.objects.filter(pk=self.cliente.pk).exists())


class FluxoCompletoTests(TestCase):
    """Compra de 20 sobe o saldo, venda de 3 baixa, venda acima do saldo é recusada."""

    def test_fluxo_pelas_telas(self):
        admin, funcionario = criar_usuarios()
        produto = criar_produto(quantidade=0)
        cliente = criar_cliente()
        hoje = timezone.localdate().isoformat()
        logar(self.client, admin)  # a compra é feita pelo Admin

        self.client.post(
            reverse("compras:registrar"),
            dados_formset(
                "itens",
                [{"produto": produto.pk, "quantidade": "20", "valor_unitario": "4.00"}],
                fornecedor=produto.fornecedor.pk,
                data=hoje,
            ),
        )
        produto.refresh_from_db()
        self.assertEqual(produto.quantidade_estoque, 20)
        self.client.logout()
        logar(self.client, funcionario)  # e a venda, pelo funcionário no balcão

        venda = dados_formset("itens", [{"produto": produto.pk, "quantidade": "3"}], cliente=cliente.pk, data=hoje)
        self.client.post(reverse("vendas:registrar"), venda)
        produto.refresh_from_db()
        self.assertEqual(produto.quantidade_estoque, 17)

        venda["itens-0-quantidade"] = "18"
        resposta = self.client.post(reverse("vendas:registrar"), venda)
        self.assertContains(resposta, "Estoque insuficiente")
        produto.refresh_from_db()
        self.assertEqual(produto.quantidade_estoque, 17)
        self.assertEqual((Compra.objects.count(), Venda.objects.count()), (1, 1))
