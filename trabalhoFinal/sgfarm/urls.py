"""
URL configuration for sgfarm project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path

from . import views
from usuarios import views as usuarios_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('usuarios/', include('usuarios.urls')),
    path('produtos/', include('produtos.urls')),
    path('categorias/', include('produtos.urls_categorias')),
    path('estoque/', include('produtos.urls_estoque')),
    path('fornecedores/', include('fornecedores.urls')),
    path('clientes/', include('clientes.urls')),
    path('compras/', include('compras.urls')),
    path('vendas/', include('vendas.urls')),
    path('caixa/', include('caixa.urls')),
    path('page-login.html', usuarios_views.login, name='legacy_page_login'),
    path('index.html', views.dashboard, name='legacy_index_html'),
    path('tables-basic.html', views.tables_basic, name='legacy_tables_basic_html'),
    path('ui-forms.html', views.ui_forms, name='legacy_ui_forms_html'),
    path('ui-buttons.html', views.ui_buttons, name='legacy_ui_buttons_html'),
    path('page-blank.html', views.em_desenvolvimento, name='legacy_page_blank_html'),
    path('page-404.html', views.pagina_404_template, name='legacy_page_404_html'),
    path('', views.root_redirect, name='root_redirect'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('tables-basic/', views.tables_basic, name='tables_basic'),
    path('ui-forms/', views.ui_forms, name='ui_forms'),
    path('ui-buttons/', views.ui_buttons, name='ui_buttons'),
    path('em-desenvolvimento/', views.em_desenvolvimento, name='em_desenvolvimento'),
    path('page-404/', views.pagina_404_template, name='pagina_404_template'),
]

