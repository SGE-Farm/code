from usuarios.models import Admin, Funcionario
from usuarios.permissions import Permissao

# Contorno temporário: o middleware de usuários carrega o usuário da sessão como
# `Usuario` (classe base), e `possuiPermissao()` decide o perfil com
# `isinstance(self, Admin)`. Por isso a permissão é sempre negada.
# Aqui o usuário é recarregado como `Admin` ou `Funcionario` antes de consultar
# `possuiPermissao()`, sem alterar o módulo de usuários. Remover quando o módulo
# de usuários for corrigido.
_ATRIBUTO_CACHE = "_sgfarm_usuario_perfilado"


def usuario_com_perfil(request):
    """Retorna o usuário logado como instância de Admin/Funcionario, ou None."""
    usuario = getattr(request, "usuario", None)
    if usuario is None:
        return None
    if not hasattr(request, _ATRIBUTO_CACHE):
        perfilado = usuario
        if not isinstance(usuario, (Admin, Funcionario)):
            perfilado = (
                Admin.objects.filter(pk=usuario.pk).first()
                or Funcionario.objects.filter(pk=usuario.pk).first()
                or usuario
            )
        setattr(request, _ATRIBUTO_CACHE, perfilado)
    return getattr(request, _ATRIBUTO_CACHE)


def tem_permissao(request, permissao: Permissao) -> bool:
    usuario = usuario_com_perfil(request)
    return usuario is not None and usuario.possuiPermissao(permissao)

