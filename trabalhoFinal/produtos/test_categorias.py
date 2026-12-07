from django.test import TestCase
from django.urls import reverse

from core.testing import criar_usuarios, logar

from .models import Categoria
from .tests import criar_produto


class CategoriaAcessoTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.categoria = Categoria.objects.create(nome="Vitaminas")

    def test_sem_login_redireciona_para_autenticacao(self):
        for nome in ("listar", "cadastrar"):
            resposta = self.client.get(reverse(f"categorias:{nome}"))
            self.assertRedirects(
                resposta,
                f"{reverse('usuarios_login')}?next={reverse(f'categorias:{nome}')}",
                fetch_redirect_response=False,
            )

    def test_funcionario_recebe_403_ao_inativar_reativar_excluir(self):
        logar(self.client, self.funcionario)
        for acao in ("inativar", "reativar", "excluir"):
            url = reverse(f"categorias:{acao}", args=[self.categoria.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.categoria.refresh_from_db()
        self.assertTrue(self.categoria.status)

    def test_funcionario_consulta_e_cadastra(self):
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(reverse("categorias:listar")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("categorias:detalhar", args=[self.categoria.pk])).status_code, 200
        )
        resposta = self.client.post(reverse("categorias:cadastrar"), {"nome": "Higiene"})
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(Categoria.objects.filter(nome="Higiene").exists())


class CategoriaCrudTests(TestCase):
    def setUp(self):
        self.admin, _ = criar_usuarios()
        logar(self.client, self.admin)

    def test_cadastrar_editar_e_detalhar(self):
        resposta = self.client.post(
            reverse("categorias:cadastrar"), {"nome": "Antibióticos", "descricao": "Uso controlado"}
        )
        categoria = Categoria.objects.get(nome="Antibióticos")
        self.assertRedirects(resposta, reverse("categorias:detalhar", args=[categoria.pk]))

        self.client.post(
            reverse("categorias:editar", args=[categoria.pk]), {"nome": "Antibacterianos"}
        )
        categoria.refresh_from_db()
        self.assertEqual(categoria.nome, "Antibacterianos")

        produto = criar_produto(categoria=categoria)
        resposta = self.client.get(reverse("categorias:detalhar", args=[categoria.pk]))
        self.assertContains(resposta, produto.nome)

    def test_nome_duplicado_preserva_dados_digitados(self):
        Categoria.objects.create(nome="Vitaminas")
        resposta = self.client.post(
            reverse("categorias:cadastrar"), {"nome": "Vitaminas", "descricao": "texto digitado"}
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe uma categoria com este nome.")
        self.assertContains(resposta, "texto digitado")
        self.assertEqual(Categoria.objects.filter(nome="Vitaminas").count(), 1)

    def test_nome_obrigatorio(self):
        resposta = self.client.post(reverse("categorias:cadastrar"), {"nome": ""})
        self.assertContains(resposta, "Este campo é obrigatório.")

    def test_listagem_padrao_exibe_somente_ativas_e_filtra(self):
        Categoria.objects.create(nome="Ativa Um")
        Categoria.objects.create(nome="Inativa Dois", status=False)
        url = reverse("categorias:listar")
        resposta = self.client.get(url)
        self.assertContains(resposta, "Ativa Um")
        self.assertNotContains(resposta, "Inativa Dois")
        resposta = self.client.get(url, {"situacao": "inativos"})
        self.assertNotContains(resposta, "Ativa Um")
        self.assertContains(resposta, "Inativa Dois")
        resposta = self.client.get(url, {"situacao": "todos", "q": "dois"})
        self.assertNotContains(resposta, "Ativa Um")
        self.assertContains(resposta, "Inativa Dois")

    def test_paginacao_20_por_pagina(self):
        for i in range(25):
            Categoria.objects.create(nome=f"Categoria {i:02d}")
        resposta = self.client.get(reverse("categorias:listar"))
        self.assertEqual(len(resposta.context["page_obj"]), 20)
        resposta = self.client.get(reverse("categorias:listar"), {"page": 2})
        self.assertEqual(len(resposta.context["page_obj"]), 5)

    def test_inativar_e_reativar_confirmam_por_get_e_executam_por_post(self):
        categoria = Categoria.objects.create(nome="Vitaminas")
        url = reverse("categorias:inativar", args=[categoria.pk])
        self.assertContains(self.client.get(url), "Deseja inativar")
        categoria.refresh_from_db()
        self.assertTrue(categoria.status)

        self.client.post(url)
        categoria.refresh_from_db()
        self.assertFalse(categoria.status)

        self.client.post(reverse("categorias:reativar", args=[categoria.pk]))
        categoria.refresh_from_db()
        self.assertTrue(categoria.status)

    def test_inativar_categoria_nao_inativa_produtos(self):
        produto = criar_produto()
        self.client.post(reverse("categorias:inativar", args=[produto.categoria.pk]))
        produto.refresh_from_db()
        self.assertTrue(produto.status)

    def test_excluir_sem_vinculos(self):
        categoria = Categoria.objects.create(nome="Temporária")
        resposta = self.client.post(reverse("categorias:excluir", args=[categoria.pk]))
        self.assertRedirects(resposta, reverse("categorias:listar"))
        self.assertFalse(Categoria.objects.filter(pk=categoria.pk).exists())

    def test_excluir_com_vinculos_orienta_inativar(self):
        produto = criar_produto()
        resposta = self.client.post(
            reverse("categorias:excluir", args=[produto.categoria.pk]), follow=True
        )
        self.assertContains(resposta, "Inative o registro")
        self.assertTrue(Categoria.objects.filter(pk=produto.categoria.pk).exists())

