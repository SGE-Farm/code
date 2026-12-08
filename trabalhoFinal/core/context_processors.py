from usuarios.permissions import Permissao

from .permissoes import tem_permissao


def permissoes(request):
    """Disponibiliza `permissoes.<NOME>` nos templates para exibir ou ocultar ações.

    Apenas para a interface: a autorização é sempre verificada nas views.
    """
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"permissoes": {}}
    return {"permissoes": {p.name: tem_permissao(request, p) for p in Permissao}}

