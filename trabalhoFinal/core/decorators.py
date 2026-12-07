from functools import wraps

from django.shortcuts import render

from usuarios.decorators import usuario_login_required

from .permissoes import tem_permissao


def exige_permissao(permissao):
    """Exige login e retorna 403 quando o usuário não possui a permissão."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not tem_permissao(request, permissao):
                return render(request, "403.html", status=403)
            return view_func(request, *args, **kwargs)

        return usuario_login_required(_wrapped)

    return decorator

