"""Cadastro rápido a partir dos campos de seleção.

Nas telas de compra, venda e produto, os selects de cliente, fornecedor,
produto e categoria ganham a opção "Cadastrar novo...". Ao escolhê-la, a tela
de cadastro abre com `?next=<tela de origem>`; depois de salvar, o usuário volta
para a origem com `?novo=<pk>`, e o script `core/js/cadastro_rapido.js` restaura
o que já tinha sido preenchido e seleciona o registro criado.
"""

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from core.permissoes import tem_permissao
from usuarios.permissions import Permissao

PARAMETRO_RETORNO = "next"
PARAMETRO_NOVO = "novo"

# campo do formulário -> (rota de cadastro, rótulo da opção)
ATALHOS = {
    "cliente": ("clientes:cadastrar", "Cadastrar novo cliente"),
    "fornecedor": ("fornecedores:cadastrar", "Cadastrar novo fornecedor"),
    "produto": ("produtos:cadastrar", "Cadastrar novo produto"),
    "categoria": ("categorias:cadastrar", "Cadastrar nova categoria"),
}


def atalhos_cadastro(request, *campos):
    """Atalhos dos campos informados, se o usuário puder cadastrar."""
    if not tem_permissao(request, Permissao.CADASTRAR):
        return {}
    return {
        campo: {"url": reverse(ATALHOS[campo][0]), "rotulo": ATALHOS[campo][1]}
        for campo in campos
    }


def url_retorno(request):
    """URL de origem do cadastro rápido, aceita somente se for interna ao sistema."""
    url = request.POST.get(PARAMETRO_RETORNO) or request.GET.get(PARAMETRO_RETORNO) or ""
    if url.startswith("/") and url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return url
    return ""


def redirecionar_apos_cadastro(request, obj, rota_padrao):
    """Volta para a tela de origem com o registro criado; sem origem, vai para o detalhe."""
    retorno = url_retorno(request)
    if not retorno:
        return redirect(rota_padrao, pk=obj.pk)
    partes = urlsplit(retorno)
    parametros = [(k, v) for k, v in parse_qsl(partes.query) if k != PARAMETRO_NOVO]
    parametros.append((PARAMETRO_NOVO, str(obj.pk)))
    return redirect(urlunsplit(partes._replace(query=urlencode(parametros))))
