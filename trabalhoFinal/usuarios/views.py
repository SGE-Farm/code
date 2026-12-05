from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .session_auth import autenticar, encerrar_sessao


@require_http_methods(["GET", "POST"])
def login(request):
    if getattr(request, "usuario", None) is not None:
        return redirect("dashboard")

    next_url = request.GET.get("next") or request.POST.get("next") or ""

    if request.method == "GET":
        return render(request, "page-login.html", {"next_url": next_url})

    email = request.POST.get("email")
    senha = request.POST.get("senha")
    if autenticar(request, email=email, senha=senha):
        if next_url.startswith("/"):
            return redirect(next_url)
        return redirect("dashboard")

    return render(
        request,
        "page-login.html",
        {
            "erro_login": "Credenciais inválidas.",
            "email_informado": (email or "").strip(),
            "next_url": next_url,
        },
        status=401,
    )


@require_http_methods(["GET", "POST"])
def logout(request):
    encerrar_sessao(request)
    return redirect("usuarios_login")
