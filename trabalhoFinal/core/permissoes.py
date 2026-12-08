from usuarios.permissions import Permissao


def tem_permissao(request, permissao: Permissao) -> bool:
    """Consulta a permissão no django.contrib.auth (`user.has_perm`).

    O perfil do usuário é um grupo do auth; as permissões de cada grupo seguem
    PERMISSOES_ADMIN e PERMISSOES_FUNCIONARIO.
    """
    user = getattr(request, "user", None)
    return user is not None and user.is_authenticated and user.has_perm(permissao.perm)
