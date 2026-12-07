from django.test import TestCase
from django.urls import reverse

from core.testing import criar_usuarios, logar
from fornecedores.models import Fornecedor

from .models import Categoria, Produto
from .tests import criar_produto


class ProdutoAcessoTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.produto = criar_produto()

    def test_sem_login_redireciona_para_autenticacao(self):
        for url in (
            reverse("produtos:listar"),
            reverse("produtos:cadastrar"),
            reverse("produtos:detalhar", args=[self.produto.pk]),
            reverse("produtos:editar", args=[self.produto.pk]),
        ):
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 302, url)
            self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_recebe_403_ao_inativar_reativar_excluir(self):
        logar(self.client, self.funcionario)
        for acao in ("inativar", "reativar", "excluir"):
            url = reverse(f"produtos:{acao}", args=[self.produto.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.produto.refresh_from_db()
        self.assertTrue(self.produto.status)

    def test_funcionario_consulta_cadastra_e_edita(self):
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(reverse("produtos:listar")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("produtos:detalhar", args=[self.produto.pk])).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("produtos:editar", args=[self.produto.pk])).status_code, 200
        )


class ProdutoCrudTests(TestCase):
    def setUp(self):
        self.admin, _ = criar_usuarios()
        logar(self.client, self.admin)
        self.categoria = Categoria.objects.create(nome="Analgésicos")
        self.fornecedor = Fornecedor.objects.create(
            nome="Distribuidora", cnpj_cpf="11222333000181", telefone="71999999999", endereco="Rua A"
        )

    def dados(self, **extra):
        dados = {
            "nome": "Paracetamol 750mg",
            "codigo": "07891234",
            "descricao": "Caixa com 20 comprimidos",
            "categoria": self.categoria.pk,
            "fornecedor": self.fornecedor.pk,
            "preco_venda": "12.50",
            "quantidade_estoque": "30",
            "estoque_minimo": "5",
        }
        dados.update(extra)
        return dados

    def test_cadastrar_produto(self):
        resposta = self.client.post(reverse("produtos:cadastrar"), self.dados())
        produto = Produto.objects.get()
        self.assertRedirects(resposta, reverse("produtos:detalhar", args=[produto.pk]))
        self.assertEqual(produto.codigo, "07891234")
        self.assertEqual(produto.quantidade_estoque, 30)
        self.assertEqual(produto.categoria, self.categoria)
        self.assertEqual(produto.fornecedor, self.fornecedor)

    def test_nao_cadastra_produto_sem_categoria(self):
        resposta = self.client.post(reverse("produtos:cadastrar"), self.dados(categoria=""))
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("categoria", resposta.context["form"].errors)
        self.assertFalse(Produto.objects.exists())

    def test_nao_cadastra_produto_sem_fornecedor(self):
        resposta = self.client.post(reverse("produtos:cadastrar"), self.dados(fornecedor=""))
        self.assertIn("fornecedor", resposta.context["form"].errors)
        self.assertFalse(Produto.objects.exists())

    def test_validacoes_de_cadastro_preservam_dados_digitados(self):
        casos = (
            {"preco_venda": "0"},
            {"preco_venda": "-1"},
            {"codigo": "78A91"},
            {"quantidade_estoque": "-1"},
            {"estoque_minimo": "-1"},
        )
        for extra in casos:
            resposta = self.client.post(reverse("produtos:cadastrar"), self.dados(**extra))
            self.assertEqual(resposta.status_code, 200, extra)
            self.assertContains(resposta, "Caixa com 20 comprimidos")
        self.assertFalse(Produto.objects.exists())

    def test_codigo_duplicado_e_recusado(self):
        criar_produto(codigo="07891234")
        resposta = self.client.post(reverse("produtos:cadastrar"), self.dados())
        self.assertContains(resposta, "Já existe um produto com este código.")

    def test_formulario_oferece_somente_categorias_e_fornecedores_ativos(self):
        inativa = Categoria.objects.create(nome="Descontinuada", status=False)
        resposta = self.client.get(reverse("produtos:cadastrar"))
        categorias = resposta.context["form"].fields["categoria"].queryset
        self.assertIn(self.categoria, categorias)
        self.assertNotIn(inativa, categorias)

        resposta = self.client.post(reverse("produtos:cadastrar"), self.dados(categoria=inativa.pk))
        self.assertIn("categoria", resposta.context["form"].errors)
        self.assertFalse(Produto.objects.exists())

    def test_edicao_mantem_categoria_e_fornecedor_inativos_do_produto(self):
        produto = criar_produto(categoria=self.categoria, fornecedor=self.fornecedor)
        self.categoria.inativar()
        self.fornecedor.inativar()
        resposta = self.client.get(reverse("produtos:editar", args=[produto.pk]))
        form = resposta.context["form"]
        self.assertIn(self.categoria, form.fields["categoria"].queryset)
        self.assertIn(self.fornecedor, form.fields["fornecedor"].queryset)

        resposta = self.client.post(
            reverse("produtos:editar", args=[produto.pk]), self.dados(nome="Nome Editado")
        )
        self.assertEqual(resposta.status_code, 302)
        produto.refresh_from_db()
        self.assertEqual(produto.nome, "Nome Editado")

    def test_edicao_nao_exibe_nem_altera_quantidade_em_estoque(self):
        produto = criar_produto(quantidade=10)
        resposta = self.client.get(reverse("produtos:editar", args=[produto.pk]))
        self.assertNotIn("quantidade_estoque", resposta.context["form"].fields)

        resposta = self.client.post(
            reverse("produtos:editar", args=[produto.pk]),
            self.dados(nome="Editado", quantidade_estoque="999"),
        )
        self.assertEqual(resposta.status_code, 302)
        produto.refresh_from_db()
        self.assertEqual(produto.nome, "Editado")
        self.assertEqual(produto.quantidade_estoque, 10)

    def test_edicao_nao_sobrescreve_estoque_movimentado_durante_a_edicao(self):
        produto = criar_produto(quantidade=10)
        url = reverse("produtos:editar", args=[produto.pk])
        self.client.get(url)
        Produto.objects.get(pk=produto.pk).adicionarEstoque(5)  # ex.: compra simultânea
        self.client.post(url, self.dados(nome="Editado"))
        produto.refresh_from_db()
        self.assertEqual(produto.quantidade_estoque, 15)

    def test_edicao_preserva_relacionamentos(self):
        produto = criar_produto(categoria=self.categoria, fornecedor=self.fornecedor)
        outra = Categoria.objects.create(nome="Vitaminas")
        self.client.post(
            reverse("produtos:editar", args=[produto.pk]), self.dados(categoria=outra.pk)
        )
        produto.refresh_from_db()
        self.assertEqual(produto.categoria, outra)
        self.assertEqual(produto.fornecedor, self.fornecedor)

    def test_pesquisa_e_filtros(self):
        outra = Categoria.objects.create(nome="Vitaminas")
        outro_fornecedor = Fornecedor.objects.create(
            nome="Farma Norte", cnpj_cpf="52998224725", telefone="1", endereco="Rua B"
        )
        a = criar_produto(nome="Dipirona", codigo="111", categoria=self.categoria, fornecedor=self.fornecedor)
        b = criar_produto(nome="Vitamina C", codigo="222", categoria=outra, fornecedor=outro_fornecedor)
        inativo = criar_produto(nome="Dipirona Gotas", codigo="333", categoria=self.categoria, fornecedor=self.fornecedor)
        inativo.inativar()
        url = reverse("produtos:listar")

        def resultado(**params):
            return list(self.client.get(url, params).context["page_obj"])

        self.assertEqual(resultado(), [a, b])
        self.assertEqual(resultado(q="dipi"), [a])
        self.assertEqual(resultado(q="222"), [b])
        self.assertEqual(resultado(categoria=outra.pk), [b])
        self.assertEqual(resultado(fornecedor=self.fornecedor.pk), [a])
        self.assertEqual(resultado(situacao="inativos"), [inativo])
        self.assertEqual(resultado(situacao="todos", q="dipirona"), [a, inativo])

    def test_alerta_de_estoque_na_listagem_e_no_detalhe(self):
        baixo = criar_produto(nome="Baixo", codigo="1", quantidade=10, estoque_minimo=10)
        criar_produto(nome="Normal", codigo="2", quantidade=11, estoque_minimo=10)
        resposta = self.client.get(reverse("produtos:listar"))
        self.assertContains(resposta, "Estoque baixo", count=1)
        resposta = self.client.get(reverse("produtos:detalhar", args=[baixo.pk]))
        self.assertContains(resposta, "precisa de reposição")

    def test_inativar_reativar_e_excluir(self):
        produto = criar_produto()
        self.assertContains(
            self.client.get(reverse("produtos:inativar", args=[produto.pk])), "Deseja inativar"
        )
        self.client.post(reverse("produtos:inativar", args=[produto.pk]))
        produto.refresh_from_db()
        self.assertFalse(produto.status)
        self.client.post(reverse("produtos:reativar", args=[produto.pk]))
        produto.refresh_from_db()
        self.assertTrue(produto.status)
        resposta = self.client.post(reverse("produtos:excluir", args=[produto.pk]))
        self.assertRedirects(resposta, reverse("produtos:listar"))
        self.assertFalse(Produto.objects.filter(pk=produto.pk).exists())

    def test_alteracoes_somente_por_post(self):
        produto = criar_produto()
        self.client.get(reverse("produtos:excluir", args=[produto.pk]))
        self.client.get(reverse("produtos:inativar", args=[produto.pk]))
        produto.refresh_from_db()
        self.assertTrue(produto.status)

