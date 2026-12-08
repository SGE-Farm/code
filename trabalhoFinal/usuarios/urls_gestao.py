from django.urls import path

from . import views_gestao as views

# Gestão de usuários (somente Admin). As rotas de login/logout continuam em usuarios/urls.py.
app_name = "usuarios"

urlpatterns = [
    path("", views.listar, name="listar"),
    path("novo/", views.cadastrar, name="cadastrar"),
    path("<int:pk>/", views.detalhar, name="detalhar"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/inativar/", views.inativar, name="inativar"),
    path("<int:pk>/reativar/", views.reativar, name="reativar"),
    path("<int:pk>/excluir/", views.excluir, name="excluir"),
]
