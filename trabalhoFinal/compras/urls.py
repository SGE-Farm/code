from django.urls import path

from . import views

app_name = "compras"

urlpatterns = [
    path("", views.listar, name="listar"),
    path("nova/", views.registrar, name="registrar"),
    path("<int:pk>/", views.detalhar, name="detalhar"),
    path("<int:pk>/cancelar/", views.cancelar, name="cancelar"),
]
