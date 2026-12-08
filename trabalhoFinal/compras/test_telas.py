from decimal import Decimal as D

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.testing import criar_usuarios, logar
from produtos.tests import criar_produto

from .models import Compra, ItemCompra


def dados_formset(prefixo, linhas, **cabecalho):
    """Monta o POST de cabeçalho + formset. Cada linha é um dicionário de campos."""
    dados = {
        f"{prefixo}-TOTAL_FORMS": str(len(linhas)),
        f"{prefixo}-INITIAL_FORMS": "0",
        f"{prefixo}-MIN_NUM_FORMS": "1",
        f"{prefixo}-MAX_NUM_FORMS": "1000",
        **cabecalho,
    }
    for indice, linha in enumerate(linhas):
        for campo, valor in linha.items():
            dados[f"{prefixo}-{indice}-{campo}"] = valor
    return dados


class CompraTelasTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.dipirona = criar_produto(quantidade=0)
        self.fornecedor = self.dipirona.fornecedor
        self.paracetamol = criar_produto(quantidade=5, nome="Paracetamol", codigo="0789100000002")
        self.url = reverse("compras:registrar")

    def post(self, linhas, **cabecalho):
        cabecalho.setdefault("fornecedor", self.fornecedor.pk)
        cabecalho.setdefault("data", timezone.localdate().isoformat())
        return self.client.post(self.url, dados_formset("itens", linhas, **cabecalho))

    def compra(self):
        return Compra.registrarCompra(
            self.admin,
            self.fornecedor,
            None,
            [ItemCompra(produto=self.dipirona, quantidade=10, valor_unitario=D("2.50"))],
        )

    def test_sem_login_redireciona(self):
        compra = self.compra()
        for url in (
            reverse("compras:listar"),
            self.url,
            reverse("compras:detalhar", args=[compra.pk]),
            reverse("compras:cancelar", args=[compra.pk]),
        ):
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 302, url)
            self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_nao_acessa_compras(self):
        compra = self.compra()
        logar(self.client, self.funcionario)
        for url in (
            reverse("compras:listar"),
            self.url,
            reverse("compras:detalhar", args=[compra.pk]),
            reverse("compras:cancelar", args=[compra.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        linhas = [{"produto": self.dipirona.pk, "quantidade": "10", "valor_unitario": "2.50"}]
        self.assertEqual(self.post(linhas).status_code, 403)
        self.assertEqual(Compra.objects.count(), 1)
        self.assertTrue(Compra.objects.get(pk=compra.pk).status)
        # Nenhum link para compras no menu, nas ações rápidas, no dashboard ou no fornecedor.
        for pagina in (reverse("dashboard"), reverse("fornecedores:detalhar", args=[self.fornecedor.pk])):
            resposta = self.client.get(pagina)
            self.assertNotContains(resposta, "/compras/")
            self.assertNotContains(resposta, "Nova compra")

    def test_admin_registra_e_consulta(self):
        compra = self.compra()
        logar(self.client, self.admin)
        self.assertEqual(self.client.get(reverse("compras:listar")).status_code, 200)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertEqual(self.client.get(reverse("compras:detalhar", args=[compra.pk])).status_code, 200)
        self.assertContains(self.client.get(reverse("dashboard")), reverse("compras:listar"))

    def test_registrar_dois_produtos_atualiza_estoques(self):
        logar(self.client, self.admin)
        resposta = self.post(
            [
                {"produto": self.dipirona.pk, "quantidade": "10", "valor_unitario": "2.50"},
                {"produto": "", "quantidade": "", "valor_unitario": ""},  # linha vazia
                {"produto": self.paracetamol.pk, "quantidade": "1", "valor_unitario": "9", "DELETE": "on"},
                {"produto": self.paracetamol.pk, "quantidade": "4", "valor_unitario": "1.25"},
            ]
        )
        compra = Compra.objects.get()
        self.assertRedirects(resposta, reverse("compras:detalhar", args=[compra.pk]))
        self.assertEqual(compra.usuario.pk, self.admin.pk)
        self.assertEqual(compra.itens.count(), 2)
        self.dipirona.refresh_from_db()
        self.paracetamol.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 10)
        self.assertEqual(self.paracetamol.quantidade_estoque, 9)
        detalhe = self.client.get(reverse("compras:detalhar", args=[compra.pk]))
        self.assertContains(detalhe, "R$ 30,00")
        self.assertContains(detalhe, self.fornecedor.nome)

    def test_erro_em_uma_linha_mantem_dados_digitados(self):
        logar(self.client, self.admin)
        resposta = self.post(
            [
                {"produto": self.dipirona.pk, "quantidade": "17", "valor_unitario": "3.33"},
                {"produto": self.paracetamol.pk, "quantidade": "0", "valor_unitario": "1.25"},
            ]
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "A quantidade deve ser no mínimo 1.")
        self.assertContains(resposta, 'value="17"')
        self.assertContains(resposta, 'value="3.33"')
        self.assertContains(resposta, f'<option value="{self.fornecedor.pk}" selected>')
        self.assertFalse(Compra.objects.exists())
        self.dipirona.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 0)

    def test_sem_itens_ou_produto_repetido_e_recusado(self):
        logar(self.client, self.admin)
        resposta = self.post([{"produto": "", "quantidade": "", "valor_unitario": ""}])
        self.assertContains(resposta, "Informe ao menos um item.")
        linha = {"produto": self.dipirona.pk, "quantidade": "1", "valor_unitario": "1"}
        resposta = self.post([linha, linha])
        self.assertContains(resposta, "foi informado mais de uma vez")
        self.assertFalse(Compra.objects.exists())

    def test_somente_fornecedores_e_produtos_ativos(self):
        self.paracetamol.inativar()
        inativo = self.fornecedor.__class__.objects.create(
            nome="Fornecedor Inativo", cnpj_cpf="52998224725", telefone="1", endereco="x", status=False
        )
        logar(self.client, self.admin)
        resposta = self.client.get(self.url)
        self.assertNotContains(resposta, "Fornecedor Inativo")
        self.assertNotContains(resposta, "Paracetamol")
        resposta = self.post(
            [{"produto": self.dipirona.pk, "quantidade": "1", "valor_unitario": "1"}],
            fornecedor=inativo.pk,
        )
        self.assertContains(resposta, "Selecione um fornecedor ativo.")
        self.assertFalse(Compra.objects.exists())

    def test_listagem_filtra_por_fornecedor_periodo_e_situacao(self):
        compra = self.compra()
        logar(self.client, self.admin)
        url = reverse("compras:listar")
        self.assertIn(compra, self.client.get(url).context["page_obj"])
        hoje = timezone.localdate().isoformat()
        self.assertIn(compra, self.client.get(url, {"data_inicio": hoje, "data_fim": hoje}).context["page_obj"])
        self.assertNotIn(compra, self.client.get(url, {"data_inicio": "2000-01-01", "data_fim": "2000-01-02"}).context["page_obj"])
        self.assertIn(compra, self.client.get(url, {"fornecedor": self.fornecedor.pk}).context["page_obj"])
        compra.cancelar()
        self.assertNotIn(compra, self.client.get(url).context["page_obj"])
        self.assertIn(compra, self.client.get(url, {"situacao": "canceladas"}).context["page_obj"])
        resposta = self.client.get(url, {"data_inicio": "2026-12-10", "data_fim": "2026-12-01"})
        self.assertContains(resposta, "A data inicial não pode ser posterior à data final.")

    def test_admin_cancela_com_confirmacao(self):
        compra = self.compra()
        logar(self.client, self.admin)
        url = reverse("compras:cancelar", args=[compra.pk])
        self.assertContains(self.client.get(url), "Deseja cancelar")
        self.assertTrue(Compra.objects.get(pk=compra.pk).status)
        resposta = self.client.post(url, follow=True)
        self.assertContains(resposta, "cancelada com sucesso")
        self.dipirona.refresh_from_db()
        self.assertEqual(self.dipirona.quantidade_estoque, 0)

    def test_cancelar_compra_ja_vendida_mostra_mensagem(self):
        compra = self.compra()
        self.dipirona.removerEstoque(5)
        logar(self.client, self.admin)
        resposta = self.client.post(reverse("compras:cancelar", args=[compra.pk]), follow=True)
        self.assertContains(resposta, "já foi vendida")
        self.assertTrue(Compra.objects.get(pk=compra.pk).status)

    def test_detalhe_do_fornecedor_lista_compras(self):
        compra = self.compra()
        logar(self.client, self.admin)
        resposta = self.client.get(reverse("fornecedores:detalhar", args=[self.fornecedor.pk]))
        self.assertContains(resposta, reverse("compras:detalhar", args=[compra.pk]))
        self.assertContains(resposta, "R$ 25,00")
