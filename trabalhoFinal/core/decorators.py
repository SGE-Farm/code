from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .permissoes import tem_permissao


def exige_permissao(permissao):
    """Exige login (django.contrib.auth) e retorna 403 sem a permissão."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not tem_permissao(request, permissao):
                return render(request, "403.html", status=403)
            return view_func(request, *args, **kwargs)

        return login_required(_wrapped)

    return decorator
