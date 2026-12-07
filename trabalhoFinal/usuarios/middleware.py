from .session_auth import obter_usuario_autenticado


class UsuarioAtivoMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.usuario = obter_usuario_autenticado(request)
        return self.get_response(request)
