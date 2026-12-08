from enum import StrEnum


class Permissao(StrEnum):
    GERENCIAR_USUARIOS = "GERENCIAR_USUARIOS"
    AJUSTAR_ESTOQUE = "AJUSTAR_ESTOQUE"
    REGISTRAR_COMPRA = "REGISTRAR_COMPRA"
    CADASTRAR = "CADASTRAR"
    CONSULTAR = "CONSULTAR"
    INATIVAR = "INATIVAR"
    CONSULTAR_CAIXA = "CONSULTAR_CAIXA"

    @property
    def codigo(self):
        """Codename da permissão no django.contrib.auth."""
        return self.value.lower()

    @property
    def perm(self):
        """Nome usado em `user.has_perm()`, como "usuarios.registrar_compra"."""
        return f"usuarios.{self.codigo}"

    @property
    def descricao(self):
        return DESCRICOES[self]


DESCRICOES = {
    Permissao.GERENCIAR_USUARIOS: "Pode gerenciar usuários",
    Permissao.AJUSTAR_ESTOQUE: "Pode ajustar o estoque",
    Permissao.REGISTRAR_COMPRA: "Pode registrar compras de fornecedores",
    Permissao.CADASTRAR: "Pode cadastrar",
    Permissao.CONSULTAR: "Pode consultar",
    Permissao.INATIVAR: "Pode inativar registros",
    Permissao.CONSULTAR_CAIXA: "Pode consultar o caixa",
}


# Para adicionar uma nova permissão, declare no enum Permissao (com a descrição)
# e inclua no conjunto de cada perfil que deve recebê-la. Cada perfil é um grupo
# do django.contrib.auth; as permissões dos grupos são sincronizadas com estes
# conjuntos ao final de cada `migrate` (ver usuarios.apps).
# CADASTRAR e CONSULTAR são permissões genéricas; o escopo exato é definido por
# cada módulo consumidor ao proteger suas próprias operações.
# O sistema tem um único Admin. Ele não é criado pela interface: vem dos comandos
# criar_usuarios_teste e povoar, com este e-mail.
EMAIL_ADMIN = "admin@sgfarm.com"
GRUPO_ADMIN = "Administrador"
GRUPO_FUNCIONARIO = "Funcionário"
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

