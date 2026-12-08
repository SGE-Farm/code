from datetime import datetime, timezone as dt_timezone
from decimal import Decimal as D

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core.testing import criar_usuarios, logar
from usuarios.permissions import PERMISSOES_ADMIN, PERMISSOES_FUNCIONARIO, Permissao

from .models import MovimentacaoCaixa


def em(dia):
    return datetime(2026, 12, dia, 12, 0, tzinfo=dt_timezone.utc)


class RegistroTests(TestCase):
    def test_registrar_compra_e_venda(self):
        compra = MovimentacaoCaixa.registrar_compra(1, D("100.00"), descricao="Compra 1")
        venda = MovimentacaoCaixa.registrar_venda(1, D("80.00"), D("50.00"), descricao="Venda 1")
        self.assertFalse(compra.eh_entrada)
        self.assertEqual(compra.custo, D("0"))
        self.assertTrue(venda.eh_entrada)
        self.assertEqual(venda.lucro_bruto, D("30.00"))

    def test_aceita_objeto_de_origem(self):
        class Venda:
            pk = 7

            def __str__(self):
                return "Venda #7"

        mov = MovimentacaoCaixa.registrar_venda(Venda(), D("10"), D("4"))
        self.assertEqual(mov.origem_id, 7)
        self.assertEqual(mov.descricao, "Venda #7")

    def test_mesma_operacao_nao_e_lancada_duas_vezes(self):
        MovimentacaoCaixa.registrar_venda(1, D("10"), D("5"))
        with self.assertRaises(ValidationError):
            MovimentacaoCaixa.registrar_venda(1, D("10"), D("5"))
        # Compra e venda com o mesmo identificador são operações diferentes.
        MovimentacaoCaixa.registrar_compra(1, D("10"))
        self.assertEqual(MovimentacaoCaixa.objects.count(), 2)

    def test_valores_invalidos_sao_recusados(self):
        for valor in (D("0"), D("-1")):
            with self.assertRaises(ValidationError):
                MovimentacaoCaixa.registrar_compra(1, valor)
        with self.assertRaises(ValidationError):
            MovimentacaoCaixa.registrar_venda(2, D("10"), D("-1"))
        self.assertFalse(MovimentacaoCaixa.objects.exists())

    def test_lancamentos_preservam_historico(self):
        mov = MovimentacaoCaixa.registrar_compra(1, D("10"))
        mov.valor = D("20")
        with self.assertRaises(ValidationError):
            mov.save()
        with self.assertRaises(ValidationError):
            mov.delete()
        self.assertEqual(MovimentacaoCaixa.objects.get().valor, D("10"))


class ResumoTests(TestCase):
    def test_sem_lancamentos_tudo_zerado(self):
        resumo = MovimentacaoCaixa.resumo()
        self.assertEqual(resumo["total_gasto_fornecedores"], D("0"))
        self.assertEqual(resumo["total_faturado"], D("0"))
        self.assertEqual(resumo["lucro_bruto"], D("0"))
        self.assertEqual(resumo["saldo"], D("0"))
        self.assertIsNone(resumo["margem_bruta"])

    def test_faturamento_lucro_e_saldo(self):
        MovimentacaoCaixa.registrar_compra(1, D("500.00"))
        MovimentacaoCaixa.registrar_compra(2, D("100.00"))
        MovimentacaoCaixa.registrar_venda(1, D("300.00"), D("180.00"))
        MovimentacaoCaixa.registrar_venda(2, D("100.00"), D("60.00"))
        resumo = MovimentacaoCaixa.resumo()
        self.assertEqual(resumo["total_gasto_fornecedores"], D("600.00"))
        self.assertEqual(resumo["total_faturado"], D("400.00"))
        self.assertEqual(resumo["custo_produtos_vendidos"], D("240.00"))
        # Lucro bruto considera só o custo do que foi vendido, não o total comprado.
        self.assertEqual(resumo["lucro_bruto"], D("160.00"))
        self.assertEqual(resumo["margem_bruta"], D("40"))
        self.assertEqual(resumo["saldo"], D("-200.00"))


class TelaCaixaTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.url = reverse("caixa:listar")

    def test_permissao_exclusiva_do_admin(self):
        self.assertIn(Permissao.CONSULTAR_CAIXA, PERMISSOES_ADMIN)
        self.assertNotIn(Permissao.CONSULTAR_CAIXA, PERMISSOES_FUNCIONARIO)

    def test_sem_login_redireciona(self):
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_recebe_403_e_nao_ve_menu(self):
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertNotContains(self.client.get(reverse("produtos:listar")), reverse("caixa:listar"))

    def test_admin_ve_menu_e_tela_vazia_sem_dados_ficticios(self):
        logar(self.client, self.admin)
        self.assertContains(self.client.get(reverse("produtos:listar")), reverse("caixa:listar"))
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Nenhuma movimentação registrada")
        self.assertContains(resposta, "R$ 0,00", count=4)  # os quatro cards de indicadores
        for legenda in ("Compras para abastecer o estoque", "Faturamento não é lucro", "Vendas − custo dos produtos", "Entradas (vendas) − saídas"):
            self.assertNotContains(resposta, legenda)

    def test_indicadores_e_listagem(self):
        MovimentacaoCaixa.registrar_compra(1, D("1500.00"), descricao="Compra Distribuidora")
        MovimentacaoCaixa.registrar_venda(1, D("2000.00"), D("1200.00"), descricao="Venda balcão")
        logar(self.client, self.admin)
        resposta = self.client.get(self.url)
        self.assertContains(resposta, "R$ 1.500,00")
        self.assertContains(resposta, "R$ 2.000,00")
        self.assertContains(resposta, "R$ 800,00")  # lucro bruto
        self.assertContains(resposta, "R$ 500,00")  # saldo
        self.assertContains(resposta, "Compra Distribuidora")
        self.assertContains(resposta, "Venda balcão")

    def test_filtros_de_periodo_e_tipo(self):
        MovimentacaoCaixa.registrar_compra(1, D("100"), data=em(1))
        MovimentacaoCaixa.registrar_venda(1, D("70"), D("40"), data=em(5))
        MovimentacaoCaixa.registrar_venda(2, D("30"), D("10"), data=em(10))
        logar(self.client, self.admin)

        resposta = self.client.get(self.url, {"data_inicio": "2026-12-02", "data_fim": "2026-12-07"})
        self.assertEqual(len(resposta.context["page_obj"]), 1)
        self.assertEqual(resposta.context["resumo"]["total_faturado"], D("70"))
        self.assertEqual(resposta.context["resumo"]["total_gasto_fornecedores"], D("0"))

        resposta = self.client.get(self.url, {"tipo": "saidas"})
        self.assertEqual([m.origem for m in resposta.context["page_obj"]], ["COMPRA"])
        # Os indicadores consideram o período, não o tipo exibido na lista.
        self.assertEqual(resposta.context["resumo"]["saldo"], D("0"))

    def test_periodo_invalido_nao_gera_erro(self):
        logar(self.client, self.admin)
        resposta = self.client.get(self.url, {"data_inicio": "2026-12-10", "data_fim": "2026-12-01"})
        self.assertContains(resposta, "A data inicial não pode ser posterior à data final.")
        resposta = self.client.get(self.url, {"data_inicio": "abc"})
        self.assertContains(resposta, "Informe uma data válida.")

    def test_paginacao_20(self):
        for i in range(25):
            MovimentacaoCaixa.registrar_compra(i + 1, D("1"))
        logar(self.client, self.admin)
        self.assertEqual(len(self.client.get(self.url).context["page_obj"]), 20)
