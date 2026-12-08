from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse

from usuarios.permissions import PERMISSOES_ADMIN, PERMISSOES_FUNCIONARIO, Permissao

from .decorators import exige_permissao
from .testing import criar_usuarios, logar
from .validators import normalizar_documento, validar_cpf, validar_cpf_cnpj


class ValidadoresTests(TestCase):
    def test_normalizar_documento_remove_mascara(self):
        self.assertEqual(normalizar_documento("529.982.247-25"), "52998224725")
        self.assertEqual(normalizar_documento("12.abc.345/01de-35"), "12ABC34501DE35")
        self.assertEqual(normalizar_documento(None), "")

    def test_validar_cpf(self):
        validar_cpf("529.982.247-25")
        for invalido in ("52998224726", "11111111111", "123", "5299822472A"):
            with self.assertRaises(ValidationError):
                validar_cpf(invalido)

    def test_validar_cpf_cnpj_aceita_cpf_e_cnpj(self):
        validar_cpf_cnpj("529.982.247-25")
        validar_cpf_cnpj("11.222.333/0001-81")  # CNPJ numérico
        validar_cpf_cnpj("12.ABC.345/01DE-35")  # CNPJ alfanumérico

    def test_validar_cpf_cnpj_recusa_formatos_invalidos(self):
        for invalido in (
            "",
            "123",
            "12ABC34501DE3X",  # dígitos verificadores devem ser numéricos
            "00000000000000",
            "123456789012345",
            "52998224726",  # CPF inválido
        ):
            with self.assertRaises(ValidationError, msg=invalido):
                validar_cpf_cnpj(invalido)


class PermissaoInativarTests(TestCase):
    def test_inativar_exclusiva_do_admin(self):
        self.assertIn(Permissao.INATIVAR, PERMISSOES_ADMIN)
        self.assertNotIn(Permissao.INATIVAR, PERMISSOES_FUNCIONARIO)


@exige_permissao(Permissao.INATIVAR)
def _view_protegida(request):
    return HttpResponse("ok")


class ExigePermissaoTests(TestCase):
    def setUp(self):
        self.admin, self.funcionario = criar_usuarios()
        self.factory = RequestFactory()

    def _requisicao(self, usuario):
        request = self.factory.get("/protegida/")
        # Simula o AuthenticationMiddleware, que carrega o auth.User da sessão.
        request.user = User.objects.get(pk=usuario.user_id) if usuario else AnonymousUser()
        return request

    def test_sem_login_redireciona_para_autenticacao(self):
        resposta = _view_protegida(self._requisicao(None))
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta["Location"].startswith(reverse("usuarios_login")))

    def test_funcionario_recebe_403(self):
        resposta = _view_protegida(self._requisicao(self.funcionario))
        self.assertEqual(resposta.status_code, 403)

    def test_admin_tem_acesso(self):
        resposta = _view_protegida(self._requisicao(self.admin))
        self.assertEqual(resposta.status_code, 200)


class NavegacaoTests(TestCase):
    def setUp(self):
        self.admin, _ = criar_usuarios()

    def test_login_continua_funcionando_e_menu_abre(self):
        logar(self.client, self.admin)
        resposta = self.client.get(reverse("dashboard"))
        self.assertEqual(resposta.status_code, 200)

