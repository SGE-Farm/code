from django.shortcuts import redirect, render

from usuarios.decorators import usuario_login_required


@usuario_login_required
def dashboard(request):
    return render(request, "index.html")


@usuario_login_required
def tables_basic(request):
    return render(request, "tables-basic.html")


@usuario_login_required
def ui_forms(request):
    return render(request, "ui-forms.html")


@usuario_login_required
def ui_buttons(request):
    return render(request, "ui-buttons.html")


@usuario_login_required
def em_desenvolvimento(request):
    return render(request, "page-blank.html")


@usuario_login_required
def pagina_404_template(request):
    return render(request, "page-404.html")


def root_redirect(request):
    if getattr(request, "usuario", None) is None:
        return redirect("usuarios_login")
    return redirect("dashboard")
