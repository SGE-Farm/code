from django import template

from core.validators import normalizar_documento

register = template.Library()


@register.filter
def documento(valor):
    """Formata CPF (000.000.000-00) ou CNPJ (00.000.000/0000-00) para exibição."""
    doc = normalizar_documento(valor)
    if len(doc) == 11:
        return f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
    if len(doc) == 14:
        return f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
    return valor


@register.filter
def moeda(valor):
    """Formata valores monetários no padrão brasileiro (R$ 1.234,56)."""
    if valor in (None, ""):
        return ""
    texto = f"{abs(valor):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"−R$ {texto}" if valor < 0 else f"R$ {texto}"



# Seções do menu, usadas no breadcrumb: namespace -> (rótulo, rota da listagem).
SECOES = {
    "produtos": ("Produtos", "produtos:listar"),
    "categorias": ("Categorias", "categorias:listar"),
    "fornecedores": ("Fornecedores", "fornecedores:listar"),
    "clientes": ("Clientes", "clientes:listar"),
    "estoque": ("Estoque", "estoque:listar"),
    "compras": ("Compras", "compras:listar"),
    "vendas": ("Vendas", "vendas:listar"),
    "caixa": ("Caixa", "caixa:listar"),
    "usuarios": ("Usuários", "usuarios:listar"),
}


@register.simple_tag(takes_context=True)
def url_retorno(context):
    """Tela de origem do cadastro rápido (?next=), validada; vazio se não houver."""
    from core.cadastro_rapido import url_retorno as _url_retorno

    request = context.get("request")
    return _url_retorno(request) if request else ""


@register.simple_tag(takes_context=True)
def secao_atual(context):
    """Seção da página atual para o breadcrumb: rótulo e link (None na própria listagem)."""
    from django.urls import reverse

    request = context.get("request")
    match = getattr(request, "resolver_match", None)
    if not match or match.namespace not in SECOES:
        return None
    rotulo, rota = SECOES[match.namespace]
    return {"rotulo": rotulo, "url": None if match.url_name == "listar" else reverse(rota)}
