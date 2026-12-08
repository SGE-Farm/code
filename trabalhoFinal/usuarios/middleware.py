from django.contrib.auth import logout

from .models import Usuario


class UsuarioAtivoMiddleware:
    """Disponibiliza em `request.usuario` o perfil (Admin ou Funcionario) do login.

    Fica depois do AuthenticationMiddleware, que carrega `request.user` da sessão.
    O django.contrib.auth já recusa usuários inativos; aqui também se encerra a
    sessão de um login sem perfil no sistema ou com o perfil inativado.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.usuario = None
        if request.user.is_authenticated:
            usuario = Usuario.do_user(request.user)
            if usuario is None or not usuario.status:
                logout(request)
            else:
                request.usuario = usuario
        return self.get_response(request)
