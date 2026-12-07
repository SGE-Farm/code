from django.core.paginator import Paginator
from django.db.models import Q

POR_PAGINA = 20

SITUACOES = (
    ("ativos", "Ativos"),
    ("inativos", "Inativos"),
    ("todos", "Todos"),
)


def filtrar_situacao(request, queryset):
    """Filtra por `situacao` (padrão: somente ativos)."""
    situacao = request.GET.get("situacao", "ativos")
    if situacao == "inativos":
        return queryset.filter(status=False), situacao
    if situacao == "todos":
        return queryset, situacao
    return queryset.filter(status=True), "ativos"


def pesquisar(request, queryset, campos):
    """Pesquisa o termo `q` (icontains) em qualquer um dos campos informados."""
    termo = request.GET.get("q", "").strip()
    if termo:
        filtro = Q()
        for campo in campos:
            filtro |= Q(**{f"{campo}__icontains": termo})
        queryset = queryset.filter(filtro)
    return queryset, termo


def paginar(request, queryset):
    return Paginator(queryset, POR_PAGINA).get_page(request.GET.get("page"))

