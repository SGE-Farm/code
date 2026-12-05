from functools import wraps
from urllib.parse import quote

from django.http import HttpResponseRedirect
from django.urls import reverse


def usuario_login_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if getattr(request, "usuario", None) is None:
            login_url = reverse("usuarios_login")
            next_param = quote(request.get_full_path(), safe="/?:=&")
            return HttpResponseRedirect(f"{login_url}?next={next_param}")
        return view_func(request, *args, **kwargs)

    return _wrapped
