from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from core.testing import SENHA, criar_usuarios, logar

from .models import Funcionario, Usuario
from .permissions import GRUPO_ADMIN, GRUPO_FUNCIONARIO, PERMISSOES_ADMIN, PERMISSOES_FUNCIONARIO, Permissao


class DjangoAuthTests(TestCase):
    """Login, sessão e controle de acesso feitos pelo django.contrib.auth."""

    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()

    def test_cada_usuario_tem_um_auth_user_com_hash_e_grupo(self):
        user = User.objects.get(pk=self.funcionario.user_id)
        self.assertEqual(user.username, "func@teste.com")
        self.assertTrue(user.password.startswith(("pbkdf2", "argon2", "bcrypt", "scrypt")))
        self.assertTrue(user.check_password(SENHA))
        self.assertEqual(list(user.groups.values_list("name", flat=True)), [GRUPO_FUNCIONARIO])
        self.assertEqual(list(self.admin.user.groups.values_list("name", flat=True)), [GRUPO_ADMIN])

    def test_grupos_tem_as_permissoes_de_cada_perfil(self):
        for nome, conjunto in ((GRUPO_ADMIN, PERMISSOES_ADMIN), (GRUPO_FUNCIONARIO, PERMISSOES_FUNCIONARIO)):
            codigos = set(Group.objects.get(name=nome).permissions.values_list("codename", flat=True))
            self.assertEqual(codigos, {p.codigo for p in conjunto})
        funcionario = User.objects.get(pk=self.funcionario.user_id)
        self.assertTrue(funcionario.has_perm("usuarios.cadastrar"))
        self.assertFalse(funcionario.has_perm("usuarios.registrar_compra"))
        self.assertTrue(User.objects.get(pk=self.admin.user_id).has_perm(Permissao.REGISTRAR_COMPRA.perm))

    def test_login_grava_o_auth_user_na_sessao(self):
        logar(self.client, self.admin)
        self.assertEqual(int(self.client.session[SESSION_KEY]), self.admin.user_id)
        resposta = self.client.get(reverse("dashboard"))
        self.assertEqual(resposta.wsgi_request.user.pk, self.admin.user_id)
        self.assertEqual(resposta.wsgi_request.usuario.pk, self.admin.pk)
        self.assertEqual(self.client.session.get_expiry_age(), settings.SESSION_COOKIE_AGE)

    def test_login_recusa_senha_errada_e_aceita_email_com_maiusculas(self):
        url = reverse("usuarios_login")
        self.assertEqual(self.client.post(url, {"email": "func@teste.com", "senha": "errada"}).status_code, 401)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(self.client.post(url, {"email": " FUNC@teste.com ", "senha": SENHA}).status_code, 302)

    def test_login_sem_perfil_no_sistema_e_recusado(self):
        User.objects.create_user("solto@teste.com", password=SENHA)
        resposta = self.client.post(reverse("usuarios_login"), {"email": "solto@teste.com", "senha": SENHA})
        self.assertEqual(resposta.status_code, 401)

    def test_next_externo_e_ignorado(self):
        resposta = self.client.post(
            reverse("usuarios_login"), {"email": "func@teste.com", "senha": SENHA, "next": "https://exemplo.com/"}
        )
        self.assertRedirects(resposta, reverse("dashboard"))

    def test_logout_encerra_a_sessao(self):
        logar(self.client, self.funcionario)
        self.client.get(reverse("usuarios_logout"))
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertEqual(self.client.get(reverse("vendas:listar")).status_code, 302)

    def test_trocar_a_senha_encerra_sessoes_abertas(self):
        logar(self.client, self.funcionario)
        self.funcionario.alterarSenha("outraSenha")
        self.assertEqual(self.client.get(reverse("vendas:listar")).status_code, 302)
        self.assertTrue(Usuario.objects.get(pk=self.funcionario.pk).autenticar("func@teste.com", "outraSenha"))

    def test_inativar_desativa_o_auth_user(self):
        self.funcionario.inativar()
        self.assertFalse(User.objects.get(pk=self.funcionario.user_id).is_active)
        self.funcionario.ativar()
        self.assertTrue(User.objects.get(pk=self.funcionario.user_id).is_active)

    def test_excluir_usuario_exclui_o_auth_user(self):
        temp = Funcionario.objects.create(nome="Temp", email="temp@gmail.com", cpf="39053344705", senha="admin")
        user_id = temp.user_id
        Usuario.objects.filter(pk=temp.pk).delete()
        self.assertFalse(User.objects.filter(pk=user_id).exists())

    def test_trocar_email_troca_o_username(self):
        self.funcionario.email = "Novo@Teste.com"
        self.funcionario.save()
        self.assertEqual(User.objects.get(pk=self.funcionario.user_id).username, "novo@teste.com")
