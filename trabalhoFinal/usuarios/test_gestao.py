from django.test import TestCase
from django.urls import reverse

from clientes.tests import criar_cliente
from core.testing import SENHA, criar_usuarios, logar
from produtos.tests import criar_produto
from vendas.models import ItemVenda, Venda

from .models import Admin, Funcionario, Usuario


def dados(**extra):
    base = {
        "nome": "Paula Mendes",
        "cpf": "390.533.447-05",
        "email": "Paula@Gmail.com",
        "senha": "admin",
        "confirmacao": "admin",
    }
    base.update(extra)
    return base


class GestaoUsuariosAcessoTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()

    def rotas(self):
        pk = self.funcionario.pk
        return [
            reverse("usuarios:listar"),
            reverse("usuarios:cadastrar"),
            reverse("usuarios:detalhar", args=[pk]),
            reverse("usuarios:editar", args=[pk]),
            reverse("usuarios:inativar", args=[pk]),
            reverse("usuarios:reativar", args=[pk]),
            reverse("usuarios:excluir", args=[pk]),
        ]

    def test_sem_login_redireciona(self):
        for url in self.rotas():
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 302, url)
            self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_nao_acessa_nem_cria(self):
        logar(self.client, self.funcionario)
        for url in self.rotas():
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.client.post(reverse("usuarios:cadastrar"), dados()).status_code, 403)
        self.assertFalse(Usuario.objects.filter(email="paula@gmail.com").exists())
        resposta = self.client.get(reverse("dashboard"))
        self.assertNotContains(resposta, f'href="{reverse("usuarios:listar")}"')
        self.assertNotContains(resposta, reverse("usuarios:cadastrar"))

    def test_admin_ve_menu_e_atalho(self):
        logar(self.client, self.admin)
        resposta = self.client.get(reverse("dashboard"))
        self.assertContains(resposta, f'href="{reverse("usuarios:listar")}"')
        self.assertContains(resposta, reverse("usuarios:cadastrar"))

    def test_login_e_logout_continuam_funcionando(self):
        self.assertEqual(self.client.get(reverse("usuarios_login")).status_code, 200)
        logar(self.client, self.admin)
        self.assertRedirects(self.client.get(reverse("usuarios_logout")), reverse("usuarios_login"))


class GestaoUsuariosCrudTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        logar(self.client, self.admin)

    def test_cadastra_funcionario_que_consegue_entrar(self):
        resposta = self.client.post(reverse("usuarios:cadastrar"), dados())
        novo = Funcionario.objects.get(email="paula@gmail.com")
        self.assertRedirects(resposta, reverse("usuarios:detalhar", args=[novo.pk]))
        self.assertEqual(novo.cpf, "39053344705")
        self.assertNotEqual(novo.senha, "admin")  # guardada como hash
        self.assertFalse(Admin.objects.filter(pk=novo.pk).exists())
        self.client.logout()
        self.assertEqual(
            self.client.post(reverse("usuarios_login"), {"email": "paula@gmail.com", "senha": "admin"}).status_code,
            302,
        )

    def test_interface_nao_cria_administrador(self):
        tela = self.client.get(reverse("usuarios:cadastrar"))
        self.assertNotContains(tela, 'name="perfil"')
        self.assertNotContains(tela, "Administrador")
        # Mesmo forjando o campo no POST, o cadastro é sempre de Funcionário.
        self.client.post(reverse("usuarios:cadastrar"), dados(perfil="admin"))
        self.assertTrue(Funcionario.objects.filter(email="paula@gmail.com").exists())
        self.assertFalse(Admin.objects.filter(email="paula@gmail.com").exists())
        self.assertEqual(Admin.objects.count(), 1)

    def test_validacoes_do_cadastro(self):
        url = reverse("usuarios:cadastrar")
        casos = (
            (dados(cpf="111.111.111-11"), "CPF inválido."),
            (dados(email=self.funcionario.email.upper()), "Já existe um usuário com este e-mail."),
            (dados(cpf=self.funcionario.cpf), "Já existe um usuário com este CPF."),
            (dados(senha="abc", confirmacao="abc"), "A senha deve ter no mínimo 5 caracteres."),
            (dados(confirmacao="outra"), "As senhas não conferem."),
            (dados(senha="", confirmacao=""), "Este campo é obrigatório."),
        )
        for post, mensagem in casos:
            resposta = self.client.post(url, post)
            self.assertEqual(resposta.status_code, 200, mensagem)
            self.assertContains(resposta, mensagem)
            self.assertContains(resposta, 'value="Paula Mendes"')  # mantém o que foi digitado
        self.assertEqual(Usuario.objects.count(), 2)

    def test_listagem_busca_e_filtros(self):
        url = reverse("usuarios:listar")
        resposta = self.client.get(url)
        self.assertContains(resposta, "Administrador")
        self.assertContains(resposta, "(você)")
        self.assertNotContains(resposta, 'name="perfil"')
        self.assertEqual(list(self.client.get(url, {"q": "111.444"}).context["page_obj"]), [self.funcionario.usuario_ptr])
        self.funcionario.inativar()
        self.assertNotIn(self.funcionario.usuario_ptr, self.client.get(url).context["page_obj"])
        self.assertIn(self.funcionario.usuario_ptr, self.client.get(url, {"situacao": "inativos"}).context["page_obj"])

    def test_edicao_mantem_senha_se_vazia_e_troca_se_informada(self):
        url = reverse("usuarios:editar", args=[self.funcionario.pk])
        tela = self.client.get(url)
        self.assertContains(tela, "não pode ser alterado")
        self.assertNotContains(tela, 'name="perfil"')
        hash_antigo = Usuario.objects.get(pk=self.funcionario.pk).senha
        post = {"nome": "Funcionário Editado", "cpf": self.funcionario.cpf, "email": self.funcionario.email}
        self.assertRedirects(self.client.post(url, {**post, "senha": "", "confirmacao": ""}),
                             reverse("usuarios:detalhar", args=[self.funcionario.pk]))
        editado = Usuario.objects.get(pk=self.funcionario.pk)
        self.assertEqual(editado.nome, "Funcionário Editado")
        self.assertEqual(editado.senha, hash_antigo)
        self.client.post(url, {**post, "senha": "novaSenha", "confirmacao": "novaSenha"})
        self.assertTrue(Usuario.objects.get(pk=self.funcionario.pk).autenticar(self.funcionario.email, "novaSenha"))
        self.assertTrue(Funcionario.objects.filter(pk=self.funcionario.pk).exists())

    def test_inativar_e_reativar_bloqueiam_e_liberam_login(self):
        url = reverse("usuarios:inativar", args=[self.funcionario.pk])
        self.assertContains(self.client.get(url), "Deseja inativar")
        self.client.post(url)
        self.assertFalse(Usuario.objects.get(pk=self.funcionario.pk).status)
        outro = self.client_class()
        resposta = outro.post(reverse("usuarios_login"), {"email": self.funcionario.email, "senha": SENHA})
        self.assertEqual(resposta.status_code, 401)
        self.client.post(reverse("usuarios:reativar", args=[self.funcionario.pk]))
        self.assertTrue(Usuario.objects.get(pk=self.funcionario.pk).status)

    def test_excluir_sem_historico_e_bloqueado_com_vendas(self):
        sem_historico = Funcionario.objects.create(nome="Temp", email="temp@gmail.com", cpf="39053344705", senha="admin")
        resposta = self.client.post(reverse("usuarios:excluir", args=[sem_historico.pk]), follow=True)
        self.assertContains(resposta, "excluído com sucesso")
        self.assertFalse(Usuario.objects.filter(pk=sem_historico.pk).exists())

        produto = criar_produto(quantidade=5)
        Venda.registrarVenda(self.funcionario, criar_cliente(), None, [ItemVenda(produto=produto, quantidade=1)])
        resposta = self.client.post(reverse("usuarios:excluir", args=[self.funcionario.pk]), follow=True)
        self.assertContains(resposta, "Inative o registro")
        self.assertTrue(Usuario.objects.filter(pk=self.funcionario.pk).exists())

    def test_admin_nao_inativa_nem_exclui_a_si_mesmo(self):
        detalhe = self.client.get(reverse("usuarios:detalhar", args=[self.admin.pk]))
        self.assertContains(detalhe, "Este é o seu usuário")
        self.assertNotContains(detalhe, reverse("usuarios:inativar", args=[self.admin.pk]))
        for rota in ("usuarios:inativar", "usuarios:excluir"):
            resposta = self.client.post(reverse(rota, args=[self.admin.pk]), follow=True)
            self.assertContains(resposta, "seu próprio usuário")
        self.assertTrue(Usuario.objects.get(pk=self.admin.pk).status)

    def test_funcionario_inativado_perde_a_sessao(self):
        sessao = self.client_class()
        logar(sessao, self.funcionario)
        self.assertEqual(sessao.get(reverse("vendas:listar")).status_code, 200)
        self.client.post(reverse("usuarios:inativar", args=[self.funcionario.pk]))
        # O middleware encerra a sessão de quem foi inativado na próxima requisição.
        self.assertEqual(sessao.get(reverse("vendas:listar")).status_code, 302)
