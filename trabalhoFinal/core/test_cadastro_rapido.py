import json

from django.test import TestCase
from django.urls import reverse

from clientes.models import Cliente
from core.testing import criar_usuarios, logar
from fornecedores.models import Fornecedor
from produtos.models import Categoria
from produtos.tests import criar_produto


class CadastroRapidoTests(TestCase):
    """Opção "Cadastrar novo..." nos selects e retorno à tela de origem."""

    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        logar(self.client, self.funcionario)

    def atalhos(self, url):
        resposta = self.client.get(url)
        self.assertContains(resposta, "core/js/cadastro_rapido.js")
        return resposta.context["atalhos_cadastro"]

    def test_telas_de_compra_venda_e_produto_oferecem_atalhos(self):
        self.client.logout()
        logar(self.client, self.admin)
        self.assertEqual(set(self.atalhos(reverse("compras:registrar"))), {"fornecedor", "produto"})
        self.assertEqual(set(self.atalhos(reverse("vendas:registrar"))), {"cliente", "produto"})
        atalhos = self.atalhos(reverse("produtos:cadastrar"))
        self.assertEqual(set(atalhos), {"categoria", "fornecedor"})
        self.assertEqual(atalhos["fornecedor"]["url"], reverse("fornecedores:cadastrar"))

    def test_atalhos_sao_publicados_como_json(self):
        resposta = self.client.get(reverse("vendas:registrar"))
        self.assertEqual(resposta.status_code, 200)
        self.client.logout()
        logar(self.client, self.admin)
        resposta = self.client.get(reverse("compras:registrar"))
        inicio = resposta.content.decode().index('id="atalhos-cadastro"')
        trecho = resposta.content.decode()[inicio:].split(">", 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(trecho)["produto"]["rotulo"], "Cadastrar novo produto")

    def test_cadastro_com_next_volta_para_origem_com_registro_novo(self):
        origem = reverse("vendas:registrar")
        url = reverse("clientes:cadastrar") + f"?next={origem}"
        tela = self.client.get(url)
        self.assertContains(tela, f'name="next" value="{origem}"')
        self.assertContains(tela, "Voltar sem cadastrar")
        resposta = self.client.post(
            url,
            {
                "nome": "Ana Lima",
                "cpf": "529.982.247-25",
                "email": "ana@gmail.com",
                "telefone": "71988887777",
                "endereco": "",
                "next": origem,
            },
        )
        cliente = Cliente.objects.get(email="ana@gmail.com")
        self.assertRedirects(resposta, f"{origem}?novo={cliente.pk}")

    def test_next_mantem_parametros_e_cadeia_de_retornos(self):
        origem = reverse("produtos:cadastrar") + "?next=" + reverse("compras:registrar")
        resposta = self.client.post(
            reverse("categorias:cadastrar"),
            {"nome": "Vitaminas", "descricao": "", "next": origem},
        )
        categoria = Categoria.objects.get(nome="Vitaminas")
        self.assertRedirects(
            resposta,
            reverse("produtos:cadastrar") + f"?next=%2Fcompras%2Fnova%2F&novo={categoria.pk}",
        )

    def test_next_externo_e_ignorado(self):
        resposta = self.client.post(
            reverse("fornecedores:cadastrar"),
            {
                "nome": "Distribuidora Norte",
                "cnpj_cpf": "11.444.777/0001-61",
                "telefone": "7133334444",
                "email": "",
                "endereco": "Av. Central, 100",
                "next": "https://exemplo.com/",
            },
        )
        fornecedor = Fornecedor.objects.get(nome="Distribuidora Norte")
        self.assertRedirects(resposta, reverse("fornecedores:detalhar", args=[fornecedor.pk]))

    def test_produto_cadastrado_pela_compra_volta_selecionavel(self):
        produto = criar_produto()
        self.client.logout()
        logar(self.client, self.admin)
        origem = reverse("compras:registrar")
        resposta = self.client.get(f"{origem}?novo={produto.pk}")
        self.assertContains(resposta, f'<option value="{produto.pk}"')

    def test_sem_permissao_de_cadastro_nao_ha_atalhos(self):
        from core.cadastro_rapido import atalhos_cadastro

        class RequisicaoSemUsuario:
            usuario = None

        self.assertEqual(atalhos_cadastro(RequisicaoSemUsuario(), "cliente"), {})
