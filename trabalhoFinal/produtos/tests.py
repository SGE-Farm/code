from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from fornecedores.models import Fornecedor

from .models import Categoria, Produto


def criar_produto(quantidade=10, estoque_minimo=5, **extra):
    categoria = extra.pop("categoria", None) or Categoria.objects.get_or_create(nome="Analgésicos")[0]
    fornecedor = extra.pop("fornecedor", None) or Fornecedor.objects.get_or_create(
        cnpj_cpf="11222333000181",
        defaults={"nome": "Distribuidora", "telefone": "71999999999", "endereco": "Rua A, 1"},
    )[0]
    dados = {
        "nome": "Dipirona 500mg",
        "codigo": "0789100000001",
        "preco_venda": Decimal("9.90"),
        "quantidade_estoque": quantidade,
        "estoque_minimo": estoque_minimo,
        "categoria": categoria,
        "fornecedor": fornecedor,
    }
    dados.update(extra)
    return Produto.objects.create(**dados)


class MovimentacaoEstoqueTests(TestCase):
    def setUp(self):
        self.produto = criar_produto(quantidade=10)

    def test_adicionar_5_a_10_resulta_15(self):
        self.produto.adicionarEstoque(5)
        self.assertEqual(self.produto.quantidade_estoque, 15)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 15)

    def test_remover_11_de_10_e_recusado_e_saldo_permanece(self):
        with self.assertRaises(ValidationError):
            self.produto.removerEstoque(11)
        self.assertEqual(self.produto.quantidade_estoque, 10)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 10)

    def test_remover_ate_zerar_e_permitido(self):
        self.produto.removerEstoque(10)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 0)

    def test_quantidade_zero_ou_negativa_e_recusada(self):
        for quantidade in (0, -1):
            with self.assertRaises(ValidationError):
                self.produto.adicionarEstoque(quantidade)
            with self.assertRaises(ValidationError):
                self.produto.removerEstoque(quantidade)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade_estoque, 10)


class EstoqueMinimoTests(TestCase):
    def test_alerta_quando_igual_ou_abaixo_do_minimo(self):
        for quantidade, esperado in ((9, True), (10, True), (11, False)):
            produto = criar_produto(quantidade=quantidade, estoque_minimo=10, codigo=f"10{quantidade}")
            self.assertEqual(produto.verificarEstoqueMinimo(), esperado, quantidade)


class ModelsTests(TestCase):
    def test_inativar_e_reativar_salvam_status(self):
        produto = criar_produto()
        for obj in (produto, produto.categoria, produto.fornecedor):
            obj.inativar()
            obj.refresh_from_db()
            self.assertFalse(obj.status)
            obj.reativar()
            obj.refresh_from_db()
            self.assertTrue(obj.status)

    def test_codigo_aceita_zero_a_esquerda_e_recusa_letras(self):
        produto = criar_produto(codigo="0012345")
        produto.full_clean()
        self.assertEqual(produto.codigo, "0012345")
        produto.codigo = "12A45"
        with self.assertRaises(ValidationError):
            produto.full_clean()

    def test_preco_deve_ser_maior_que_zero(self):
        produto = criar_produto()
        produto.preco_venda = Decimal("0")
        with self.assertRaises(ValidationError):
            produto.full_clean()

    def test_produto_exige_categoria(self):
        produto = criar_produto()
        produto.categoria = None
        with self.assertRaises(ValidationError) as ctx:
            produto.full_clean()
        self.assertIn("categoria", ctx.exception.message_dict)

