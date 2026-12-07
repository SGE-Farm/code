from django.test import TestCase
from django.urls import reverse

from core.testing import criar_usuarios, logar

from .tests import criar_produto


class EstoqueTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.url = reverse("estoque:listar")

    def test_rota(self):
        self.assertEqual(self.url, "/estoque/")

    def test_sem_login_redireciona_para_autenticacao(self):
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_consulta_estoque(self):
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_lista_somente_ativos_com_quantidades(self):
        logar(self.client, self.funcionario)
        ativo = criar_produto(nome="Ativo", codigo="1", quantidade=42, estoque_minimo=7)
        inativo = criar_produto(nome="Inativo", codigo="2")
        inativo.inativar()
        resposta = self.client.get(self.url)
        self.assertEqual(list(resposta.context["page_obj"]), [ativo])
        self.assertContains(resposta, "42")
        self.assertContains(resposta, "7")

    def test_alerta_com_minimo_10(self):
        logar(self.client, self.funcionario)
        p9 = criar_produto(nome="Nove", codigo="9", quantidade=9, estoque_minimo=10)
        p10 = criar_produto(nome="Dez", codigo="10", quantidade=10, estoque_minimo=10)
        p11 = criar_produto(nome="Onze", codigo="11", quantidade=11, estoque_minimo=10)

        resposta = self.client.get(self.url, {"baixo": "1"})
        self.assertEqual(list(resposta.context["page_obj"]), [p10, p9])
        self.assertEqual(resposta.context["total_baixo"], 2)

        resposta = self.client.get(self.url)
        self.assertEqual(list(resposta.context["page_obj"]), [p10, p9, p11])
        self.assertContains(resposta, "Estoque baixo: repor", count=2)
        self.assertContains(resposta, 'class="table-danger"', count=2)

    def test_pesquisa(self):
        logar(self.client, self.funcionario)
        a = criar_produto(nome="Dipirona", codigo="0789")
        criar_produto(nome="Vitamina", codigo="555")
        self.assertEqual(list(self.client.get(self.url, {"q": "dipi"}).context["page_obj"]), [a])
        self.assertEqual(list(self.client.get(self.url, {"q": "0789"}).context["page_obj"]), [a])

