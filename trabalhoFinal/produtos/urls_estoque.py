from django.urls import path

from . import views_estoque as views

app_name = "estoque"

urlpatterns = [
    path("", views.listar, name="listar"),
]

