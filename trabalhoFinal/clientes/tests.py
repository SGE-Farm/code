from django.test import TestCase
from django.urls import reverse

from core.testing import criar_usuarios, logar

from .models import Cliente

DADOS = {
    "nome": "Maria Souza",
    "cpf": "529.982.247-25",
    "email": "maria@email.com",
    "telefone": "(71) 98888-0000",
    "endereco": "Rua das Flores, 10",
}


def criar_cliente(**extra):
    dados = {**DADOS, "cpf": "52998224725", **extra}
    return Cliente.objects.create(**dados)


class ClienteAcessoTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.cliente = criar_cliente()

    def test_sem_login_redireciona_para_autenticacao(self):
        for nome, args in (("listar", []), ("cadastrar", []), ("detalhar", [self.cliente.pk])):
            resposta = self.client.get(reverse(f"clientes:{nome}", args=args))
            self.assertEqual(resposta.status_code, 302)
            self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_recebe_403_ao_inativar_reativar_excluir(self):
        logar(self.client, self.funcionario)
        for acao in ("inativar", "reativar", "excluir"):
            url = reverse(f"clientes:{acao}", args=[self.cliente.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Cliente.objects.get(pk=self.cliente.pk).status)

    def test_funcionario_consulta_e_cadastra(self):
        logar(self.client, self.funcionario)
        self.assertEqual(self.client.get(reverse("clientes:listar")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("clientes:detalhar", args=[self.cliente.pk])).status_code, 200
        )
        self.client.post(reverse("clientes:cadastrar"), {**DADOS, "cpf": "111.444.777-35"})
        self.assertTrue(Cliente.objects.filter(cpf="11144477735").exists())


class ClienteCrudTests(TestCase):
    def setUp(self):
        self.admin, _ = criar_usuarios()
        logar(self.client, self.admin)

    def test_cadastro_com_mascara_armazena_sem_mascara(self):
        resposta = self.client.post(reverse("clientes:cadastrar"), DADOS)
        cliente = Cliente.objects.get()
        self.assertRedirects(resposta, reverse("clientes:detalhar", args=[cliente.pk]))
        self.assertEqual(cliente.cpf, "52998224725")
        self.assertTrue(cliente.status)

    def test_cpf_invalido_e_recusado_mantendo_dados(self):
        for cpf in ("529.982.247-26", "111.111.111-11", "123"):
            resposta = self.client.post(
                reverse("clientes:cadastrar"), {**DADOS, "cpf": cpf, "nome": "Nome Digitado"}
            )
            self.assertEqual(resposta.status_code, 200, cpf)
            self.assertContains(resposta, "CPF inválido.", count=1)
            self.assertContains(resposta, "Nome Digitado")
        self.assertFalse(Cliente.objects.exists())

    def test_cpf_repetido_e_recusado(self):
        criar_cliente()
        resposta = self.client.post(reverse("clientes:cadastrar"), {**DADOS, "nome": "Outro"})
        self.assertContains(resposta, "Já existe um cliente com este CPF.")
        self.assertContains(resposta, "Outro")
        self.assertEqual(Cliente.objects.count(), 1)

    def test_editar_mantendo_o_proprio_cpf(self):
        cliente = criar_cliente()
        self.client.post(reverse("clientes:editar", args=[cliente.pk]), {**DADOS, "nome": "Novo Nome"})
        cliente.refresh_from_db()
        self.assertEqual(cliente.nome, "Novo Nome")

    def test_pesquisa_por_nome_e_cpf(self):
        criar_cliente()
        criar_cliente(nome="João Lima", cpf="11144477735")
        url = reverse("clientes:listar")
        resposta = self.client.get(url, {"q": "joão"})
        self.assertContains(resposta, "João Lima")
        self.assertNotContains(resposta, "Maria Souza")
        resposta = self.client.get(url, {"q": "529.982"})
        self.assertContains(resposta, "Maria Souza")
        self.assertNotContains(resposta, "João Lima")

    def test_inativar_reativar_e_listagem_por_situacao(self):
        cliente = criar_cliente()
        self.client.post(reverse("clientes:inativar", args=[cliente.pk]))
        cliente.refresh_from_db()
        self.assertFalse(cliente.status)
        resposta = self.client.get(reverse("clientes:listar"))
        self.assertNotIn(cliente, resposta.context["page_obj"])
        resposta = self.client.get(reverse("clientes:listar"), {"situacao": "inativos"})
        self.assertIn(cliente, resposta.context["page_obj"])
        self.client.post(reverse("clientes:reativar", args=[cliente.pk]))
        cliente.refresh_from_db()
        self.assertTrue(cliente.status)

    def test_get_confirma_e_nao_executa(self):
        cliente = criar_cliente()
        for acao in ("inativar", "excluir"):
            resposta = self.client.get(reverse(f"clientes:{acao}", args=[cliente.pk]))
            self.assertEqual(resposta.status_code, 200)
        cliente.refresh_from_db()
        self.assertTrue(cliente.status)

    def test_excluir_sem_vinculos(self):
        cliente = criar_cliente()
        resposta = self.client.post(reverse("clientes:excluir", args=[cliente.pk]))
        self.assertRedirects(resposta, reverse("clientes:listar"))
        self.assertFalse(Cliente.objects.exists())
