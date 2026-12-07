from django.test import TestCase
from django.urls import reverse

from core.testing import criar_usuarios, logar
from produtos.tests import criar_produto

from .models import Fornecedor

DADOS = {
    "nome": "Distribuidora Saúde",
    "cnpj_cpf": "11.222.333/0001-81",
    "telefone": "(71) 99999-0000",
    "email": "contato@saude.com",
    "endereco": "Av. Sete, 100",
}


class FornecedorAcessoTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.fornecedor = Fornecedor.objects.create(**{**DADOS, "cnpj_cpf": "11222333000181"})

    def test_sem_login_redireciona_para_autenticacao(self):
        resposta = self.client.get(reverse("fornecedores:listar"))
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_recebe_403_ao_inativar_reativar_excluir(self):
        logar(self.client, self.funcionario)
        for acao in ("inativar", "reativar", "excluir"):
            url = reverse(f"fornecedores:{acao}", args=[self.fornecedor.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Fornecedor.objects.get(pk=self.fornecedor.pk).status)

    def test_funcionario_consulta(self):
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(reverse("fornecedores:listar")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("fornecedores:detalhar", args=[self.fornecedor.pk])).status_code,
            200,
        )


class FornecedorCrudTests(TestCase):
    def setUp(self):
        self.admin, _ = criar_usuarios()
        logar(self.client, self.admin)

    def test_cadastro_com_mascara_armazena_sem_mascara(self):
        resposta = self.client.post(reverse("fornecedores:cadastrar"), DADOS)
        fornecedor = Fornecedor.objects.get()
        self.assertRedirects(resposta, reverse("fornecedores:detalhar", args=[fornecedor.pk]))
        self.assertEqual(fornecedor.cnpj_cpf, "11222333000181")

    def test_aceita_cpf_e_cnpj_alfanumerico(self):
        for documento in ("529.982.247-25", "12.ABC.345/01DE-35"):
            self.client.post(
                reverse("fornecedores:cadastrar"), {**DADOS, "cnpj_cpf": documento}
            )
        self.assertTrue(Fornecedor.objects.filter(cnpj_cpf="52998224725").exists())
        self.assertTrue(Fornecedor.objects.filter(cnpj_cpf="12ABC34501DE35").exists())

    def test_documento_invalido_e_recusado(self):
        for documento in ("123.456.789-00", "123", "12.ABC.345/01DE-3X"):
            resposta = self.client.post(
                reverse("fornecedores:cadastrar"), {**DADOS, "cnpj_cpf": documento}
            )
            self.assertEqual(resposta.status_code, 200, documento)
        self.assertFalse(Fornecedor.objects.exists())

    def test_documento_repetido_e_recusado_preservando_dados(self):
        Fornecedor.objects.create(**{**DADOS, "cnpj_cpf": "11222333000181"})
        resposta = self.client.post(
            reverse("fornecedores:cadastrar"), {**DADOS, "nome": "Outro Nome Digitado"}
        )
        self.assertContains(resposta, "Já existe um fornecedor com este CNPJ/CPF.")
        self.assertContains(resposta, "Outro Nome Digitado")
        self.assertEqual(Fornecedor.objects.count(), 1)

    def test_editar_mantendo_o_proprio_documento(self):
        fornecedor = Fornecedor.objects.create(**{**DADOS, "cnpj_cpf": "11222333000181"})
        self.client.post(
            reverse("fornecedores:editar", args=[fornecedor.pk]), {**DADOS, "nome": "Novo Nome"}
        )
        fornecedor.refresh_from_db()
        self.assertEqual(fornecedor.nome, "Novo Nome")

    def test_pesquisa_por_nome_e_documento(self):
        Fornecedor.objects.create(**{**DADOS, "cnpj_cpf": "11222333000181"})
        Fornecedor.objects.create(**{**DADOS, "nome": "Farma Norte", "cnpj_cpf": "52998224725"})
        url = reverse("fornecedores:listar")
        resposta = self.client.get(url, {"q": "norte"})
        self.assertContains(resposta, "Farma Norte")
        self.assertNotContains(resposta, "Distribuidora Saúde")
        resposta = self.client.get(url, {"q": "11.222.333"})
        self.assertContains(resposta, "Distribuidora Saúde")
        self.assertNotContains(resposta, "Farma Norte")

    def test_detalhe_lista_produtos(self):
        produto = criar_produto()
        resposta = self.client.get(reverse("fornecedores:detalhar", args=[produto.fornecedor.pk]))
        self.assertContains(resposta, produto.nome)

    def test_inativar_reativar_e_listagem_por_situacao(self):
        fornecedor = Fornecedor.objects.create(**{**DADOS, "cnpj_cpf": "11222333000181"})
        self.client.post(reverse("fornecedores:inativar", args=[fornecedor.pk]))
        fornecedor.refresh_from_db()
        self.assertFalse(fornecedor.status)
        resposta = self.client.get(reverse("fornecedores:listar"))
        self.assertNotIn(fornecedor, resposta.context["page_obj"])
        resposta = self.client.get(reverse("fornecedores:listar"), {"situacao": "inativos"})
        self.assertIn(fornecedor, resposta.context["page_obj"])
        self.client.post(reverse("fornecedores:reativar", args=[fornecedor.pk]))
        fornecedor.refresh_from_db()
        self.assertTrue(fornecedor.status)

    def test_inativar_fornecedor_nao_inativa_produtos(self):
        produto = criar_produto()
        self.client.post(reverse("fornecedores:inativar", args=[produto.fornecedor.pk]))
        produto.refresh_from_db()
        self.assertTrue(produto.status)

    def test_excluir_sem_e_com_vinculos(self):
        livre = Fornecedor.objects.create(**{**DADOS, "cnpj_cpf": "52998224725"})
        self.client.post(reverse("fornecedores:excluir", args=[livre.pk]))
        self.assertFalse(Fornecedor.objects.filter(pk=livre.pk).exists())

        produto = criar_produto()
        resposta = self.client.post(
            reverse("fornecedores:excluir", args=[produto.fornecedor.pk]), follow=True
        )
        self.assertContains(resposta, "Inative o registro")
        self.assertTrue(Fornecedor.objects.filter(pk=produto.fornecedor.pk).exists())

