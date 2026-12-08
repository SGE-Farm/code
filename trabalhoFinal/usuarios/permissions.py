from enum import StrEnum


class Permissao(StrEnum):
    GERENCIAR_USUARIOS = "GERENCIAR_USUARIOS"
    AJUSTAR_ESTOQUE = "AJUSTAR_ESTOQUE"
    REGISTRAR_COMPRA = "REGISTRAR_COMPRA"
    CADASTRAR = "CADASTRAR"
    CONSULTAR = "CONSULTAR"
    INATIVAR = "INATIVAR"
    CONSULTAR_CAIXA = "CONSULTAR_CAIXA"


# Para adicionar uma nova permissão, declare no enum Permissao e inclua no
# conjunto de cada perfil que deve recebê-la.
# CADASTRAR e CONSULTAR são permissões genéricas; o escopo exato é definido por
# cada módulo consumidor ao proteger suas próprias operações.
# O sistema tem um único Admin. Ele não é criado pela interface: vem dos comandos
# criar_usuarios_teste e povoar, com este e-mail.
EMAIL_ADMIN = "admin@sgfarm.com"
SENHA_ADMIN_PADRAO = "admin"

PERMISSOES_ADMIN = frozenset({
    Permissao.GERENCIAR_USUARIOS,
    Permissao.AJUSTAR_ESTOQUE,
    Permissao.REGISTRAR_COMPRA,
    Permissao.CADASTRAR,
    Permissao.CONSULTAR,
    Permissao.INATIVAR,
    Permissao.CONSULTAR_CAIXA,
})

# O funcionário atende no balcão: cadastra e realiza vendas, mas não compra de
# fornecedores. O módulo de compras (registrar e consultar) é exclusivo do Admin.
PERMISSOES_FUNCIONARIO = frozenset({
    Permissao.CADASTRAR,
    Permissao.CONSULTAR,
})

