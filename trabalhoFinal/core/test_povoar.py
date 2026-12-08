from io import StringIO

from django.core.management import CommandError, call_command
from django.db.models import Sum
from django.test import TestCase, override_settings

from caixa.models import MovimentacaoCaixa
from clientes.models import Cliente
from produtos.models import Produto
from usuarios.models import Admin, Funcionario, Usuario
from vendas.models import Venda


@override_settings(DEBUG=True)
class PovoarTests(TestCase):
    def povoar(self, *args):
        saida = StringIO()
        call_command("povoar", "--dias", "10", "--clientes", "8", *args, stdout=saida)
        return saida.getvalue()

    def test_povoa_dados_coerentes(self):
        self.assertIn("Banco povoado com sucesso", self.povoar())
        # Um único Admin, admin@sgfarm.com com a senha "admin", que faz todas as compras.
        admin = Admin.objects.get()
        self.assertEqual(admin.email, "admin@sgfarm.com")
        self.assertTrue(admin.autenticar("admin@sgfarm.com", "admin"))
        self.assertTrue(Funcionario.objects.filter(email="daniel@gmail.com").exists())
        self.assertTrue(Funcionario.objects.get(email="carlos@gmail.com").autenticar("carlos@gmail.com", "admin"))
        from compras.models import Compra

        self.assertTrue(Compra.objects.exists())
        self.assertFalse(Compra.objects.exclude(usuario=admin).exists())
        self.assertTrue(all(u.email.endswith("@gmail.com") for u in Funcionario.objects.all()))
        self.assertEqual(Cliente.objects.count(), 8)
        self.assertTrue(Venda.objects.filter(cliente__isnull=True).exists())
        self.assertTrue(Venda.objects.filter(cliente__isnull=False, percentual_desconto=5).exists())
        # O estoque é exatamente o resultado das compras e vendas confirmadas.
        for produto in Produto.objects.all():
            comprado = produto.itens_compra.filter(compra__status=True).aggregate(s=Sum("quantidade"))["s"] or 0
            vendido = produto.itens_venda.filter(venda__status=True).aggregate(s=Sum("quantidade"))["s"] or 0
            self.assertEqual(produto.quantidade_estoque, comprado - vendido, produto)
        venda = Venda.objects.filter(status=True).first()
        lancamento = MovimentacaoCaixa.objects.get(origem="VENDA", origem_id=venda.pk)
        self.assertEqual(lancamento.valor, venda.calcularTotal())
        self.assertEqual(lancamento.data.date(), venda.data)

    def test_recusa_banco_com_dados_sem_limpar(self):
        self.povoar()
        with self.assertRaisesMessage(CommandError, "--limpar"):
            self.povoar()
        self.assertIn("apagados", self.povoar("--limpar"))
        self.assertEqual(Cliente.objects.count(), 8)

    def test_quantidades_configuraveis(self):
        self.povoar("--usuarios", "15", "--produtos", "70", "--fornecedores", "14")
        self.assertEqual(Usuario.objects.count(), 16)  # 15 funcionários + o administrador único
        self.assertEqual(Admin.objects.count(), 1)
        self.assertEqual(Produto.objects.count(), 70)
        self.assertTrue(Produto.objects.filter(nome__endswith="Genérico").exists())
        emails = list(Funcionario.objects.values_list("email", flat=True))
        self.assertEqual(len(emails), len(set(emails)))
        self.assertTrue(all(e.endswith("@gmail.com") and "." not in e.split("@")[0] for e in emails))
        self.assertTrue(Admin.objects.filter(email="admin@sgfarm.com").exists())
        from fornecedores.models import Fornecedor

        self.assertEqual(Fornecedor.objects.count(), 14)
        self.assertTrue(all(f.produtos.exists() for f in Fornecedor.objects.all()))

    def test_remove_outros_administradores(self):
        Admin.objects.create(nome="Extra", email="extra@gmail.com", cpf="39053344705", senha="x")
        Admin.objects.create(nome="Daniel", email="daniel@gmail.com", cpf="52998224725", senha="x")
        saida = self.povoar()
        self.assertIn("Perfis de Admin removidos", saida)
        self.assertEqual(list(Admin.objects.values_list("email", flat=True)), ["admin@sgfarm.com"])
        self.assertFalse(Usuario.objects.filter(email="extra@gmail.com").exists())
        self.assertTrue(Funcionario.objects.filter(email="daniel@gmail.com").exists())

    def test_se_vazio_povoa_banco_vazio_e_depois_nao_faz_nada(self):
        self.assertIn("Banco povoado com sucesso", self.povoar("--se-vazio"))
        vendas = Venda.objects.count()
        self.assertIn("nada a fazer", self.povoar("--se-vazio"))
        self.assertEqual(Venda.objects.count(), vendas)

    @override_settings(DEBUG=False)
    def test_se_vazio_nao_bloqueia_sem_debug(self):
        self.assertIn("ignorado", self.povoar("--se-vazio"))
        self.assertFalse(Produto.objects.exists())

    @override_settings(DEBUG=False)
    def test_exige_debug(self):
        with self.assertRaisesMessage(CommandError, "DEBUG=True"):
            self.povoar()
