from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login, name="usuarios_login"),
    path("page-login/", views.login, name="usuarios_page_login"),
    path("logout/", views.logout, name="usuarios_logout"),
]
