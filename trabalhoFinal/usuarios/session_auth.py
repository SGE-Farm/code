import os

from django.core.exceptions import PermissionDenied

from .models import Admin, Funcionario, Usuario


SESSION_USER_ID_KEY = "usuario_id"
SESSION_PROFILE_KEY = "usuario_perfil"


def _get_session_expiration_seconds() -> int:
    minutos = int(os.environ.get("USUARIOS_SESSION_EXPIRATION_MINUTES", "30"))
    if minutos <= 0:
        raise RuntimeError("USUARIOS_SESSION_EXPIRATION_MINUTES deve ser maior que zero.")
    return minutos * 60


def _get_perfil(usuario: Usuario) -> str:
    if isinstance(usuario, Admin) or Admin.objects.filter(pk=usuario.pk).exists():
        return "Admin"
    if isinstance(usuario, Funcionario) or Funcionario.objects.filter(pk=usuario.pk).exists():
        return "Funcionario"
    raise PermissionDenied("Perfil de usuário inválido.")


def autenticar(request, email: str, senha: str) -> bool:
    usuario = Usuario.objects.filter(email__iexact=(email or "").strip()).first()
    if usuario is None:
        return False
    if not usuario.autenticar(email=email, senha=senha):
        return False

    try:
        perfil = _get_perfil(usuario)
    except PermissionDenied:
        return False

    request.session.cycle_key()
    request.session[SESSION_USER_ID_KEY] = usuario.pk
    request.session[SESSION_PROFILE_KEY] = perfil
    request.session.set_expiry(_get_session_expiration_seconds())
    return True


def encerrar_sessao(request) -> None:
    request.session.flush()


def obter_usuario_autenticado(request):
    usuario_id = request.session.get(SESSION_USER_ID_KEY)
    perfil_sessao = request.session.get(SESSION_PROFILE_KEY)
    if not usuario_id or not perfil_sessao:
        return None

    usuario = Usuario.objects.filter(pk=usuario_id).first()
    if usuario is None or not usuario.status:
        request.session.flush()
        return None

    if _get_perfil(usuario) != perfil_sessao:
        request.session.flush()
        return None

    request.session.set_expiry(_get_session_expiration_seconds())
    return usuario
