from django.conf import settings
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from .models import Usuario


@require_http_methods(["GET", "POST"])
def login(request):
    if getattr(request, "usuario", None) is not None:
        return redirect(settings.LOGIN_REDIRECT_URL)

    next_url = request.GET.get("next") or request.POST.get("next") or ""

    if request.method == "GET":
        return render(request, "page-login.html", {"next_url": next_url})

    email = (request.POST.get("email") or "").strip().lower()
    senha = request.POST.get("senha") or ""
    # Backend padrão do django.contrib.auth: confere a senha e recusa inativos.
    user = authenticate(request, username=email, password=senha)
    if user is not None and Usuario.do_user(user) is not None:
        auth_login(request, user)  # troca a chave da sessão e grava o login nela
        if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            return redirect(next_url)
        return redirect(settings.LOGIN_REDIRECT_URL)

    return render(
        request,
        "page-login.html",
        {
            "erro_login": "Credenciais inválidas.",
            "email_informado": email,
            "next_url": next_url,
        },
        status=401,
    )


@require_http_methods(["GET", "POST"])
def logout(request):
    auth_logout(request)
    return redirect(settings.LOGOUT_REDIRECT_URL)
