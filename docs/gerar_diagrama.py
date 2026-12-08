"""Gera docs/diagrama-classes.png a partir dos models do Django (requer Graphviz).

Uso, na pasta trabalhoFinal, com o .env carregado:

    python ../docs/gerar_diagrama.py

Atributos, tipos, multiplicidades e métodos são lidos do código, de modo que o
diagrama sempre corresponde aos models.
"""

import inspect
import os
import subprocess
import sys
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "trabalhoFinal"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sgfarm.settings")

import django  # noqa: E402

django.setup()

from django.db import models  # noqa: E402

from caixa.models import MovimentacaoCaixa  # noqa: E402
from clientes.models import Cliente  # noqa: E402
from compras.models import Compra, ItemCompra  # noqa: E402
from fornecedores.models import Fornecedor  # noqa: E402
from produtos.models import Categoria, Produto  # noqa: E402
from usuarios.models import Admin, Funcionario, Pessoa, Usuario  # noqa: E402
from vendas.models import ItemVenda, Venda  # noqa: E402

CLASSES = [
    Pessoa, Usuario, Funcionario, Admin, Cliente,
    Categoria, Fornecedor, Produto,
    Compra, ItemCompra, Venda, ItemVenda,
    MovimentacaoCaixa,
]

# Métodos de infraestrutura do Django, que não fazem parte do domínio.
METODOS_IGNORADOS = {"save", "delete", "clean", "full_clean"}
# RF11 (ajuste manual de estoque) foi descartado: o método é só um esboço sem implementação.
METODOS_DESCARTADOS = {(Admin, "ajustarEstoque")}

# Partes (itens) que não existem sem o todo (movimentação): composição.
COMPOSICOES = {(ItemCompra, "compra"), (ItemVenda, "venda")}

TIPOS = {
    models.CharField: "str",
    models.EmailField: "str",
    models.TextField: "str",
    models.BooleanField: "bool",
    models.IntegerField: "int",
    models.PositiveIntegerField: "int",
    models.PositiveBigIntegerField: "int",
    models.DecimalField: "Decimal",
    models.DateField: "date",
    models.DateTimeField: "datetime",
}


def tipo(campo):
    nome = TIPOS.get(type(campo), type(campo).__name__)
    if isinstance(campo, models.CharField) and campo.choices:
        nome = "str {choices}"
    elif isinstance(campo, models.CharField):
        nome = f"str({campo.max_length})"
    elif isinstance(campo, models.DecimalField):
        nome = f"Decimal({campo.max_digits},{campo.decimal_places})"
    extras = []
    if campo.unique:
        extras.append("único")
    if campo.has_default() and not callable(campo.default):
        extras.append(f"= {campo.default}")
    if not campo.editable:
        extras.append("calculado")
    return nome + (f" [{', '.join(extras)}]" if extras else "")


def campos_proprios(classe):
    """Campos simples da própria classe (FKs viram associações).

    Na herança abstrata o Django copia os campos do pai para a filha; só são
    mostrados na filha os campos redefinidos (ex.: cpf único em Cliente).
    """
    pais = [base for base in classe.__mro__[1:] if base in CLASSES]
    for campo in classe._meta.local_fields:
        if campo.auto_created or campo.is_relation:
            continue
        herdado = next(
            (f for pai in pais for f in pai._meta.local_fields if f.name == campo.name), None
        )
        if herdado is not None and herdado.deconstruct()[1:] == campo.deconstruct()[1:]:
            continue
        yield campo


def metodos(classe):
    for nome, valor in classe.__dict__.items():
        if nome.startswith("_") or nome in METODOS_IGNORADOS or (classe, nome) in METODOS_DESCARTADOS:
            continue
        if isinstance(valor, property):
            yield f"/{nome}", False, True
            continue
        estatico = isinstance(valor, (classmethod, staticmethod))
        funcao = valor.__func__ if estatico else valor
        if not inspect.isfunction(funcao):
            continue
        parametros = list(inspect.signature(funcao).parameters)
        if parametros and parametros[0] in ("self", "cls") and not isinstance(valor, staticmethod):
            parametros = parametros[1:]
        yield f"{nome}({', '.join(parametros)})", estatico, False


def rotulo(classe):
    abstrata = classe._meta.abstract
    titulo = escape(classe.__name__)
    if abstrata:
        titulo = f"«abstract»<BR/><I>{titulo}</I>"
    atributos = "".join(
        f'<TR><TD ALIGN="LEFT">+ {escape(c.name)}: {escape(tipo(c))}</TD></TR>'
        for c in campos_proprios(classe)
    )
    lista_metodos = []
    for assinatura, estatico, propriedade in metodos(classe):
        texto = escape(assinatura)
        if estatico:
            texto = f"<U>{texto}</U>"
        lista_metodos.append(f'<TR><TD ALIGN="LEFT">+ {texto}</TD></TR>')
    derivados = [m for m in lista_metodos if "+ /" in m]
    operacoes = [m for m in lista_metodos if "+ /" not in m]
    return (
        '<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white">'
        f'<TR><TD BGCOLOR="#dbe7f5"><B>{titulo}</B></TD></TR>'
        f'<TR><TD><TABLE BORDER="0" CELLSPACING="0">{atributos + "".join(derivados) or "<TR><TD> </TD></TR>"}</TABLE></TD></TR>'
        f'<TR><TD><TABLE BORDER="0" CELLSPACING="0">{"".join(operacoes) or "<TR><TD> </TD></TR>"}</TABLE></TD></TR>'
        "</TABLE>>"
    )


def gerar_dot():
    linhas = [
        "digraph SGFarm {",
        '  graph [rankdir=BT, splines=ortho, nodesep=0.6, ranksep=0.9, fontname="Helvetica", '
        'label="SGFarm: diagrama de classes (gerado a partir dos models)", labelloc=t, fontsize=18];',
        '  node [shape=plain, fontname="Helvetica", fontsize=10];',
        '  edge [fontname="Helvetica", fontsize=9];',
    ]
    for classe in CLASSES:
        linhas.append(f"  {classe.__name__} [label={rotulo(classe)}];")

    for classe in CLASSES:
        # Herança (inclusive da classe abstrata Pessoa).
        for base in classe.__bases__:
            if base in CLASSES:
                linhas.append(f"  {classe.__name__} -> {base.__name__} [arrowhead=empty];")
        # Associações por ForeignKey declaradas na própria classe.
        for campo in classe._meta.local_fields:
            if not campo.many_to_one or campo.remote_field.parent_link:
                continue
            alvo = campo.related_model
            if alvo not in CLASSES:
                continue
            composicao = (classe, campo.name) in COMPOSICOES
            seta = "arrowhead=diamond" if composicao else "arrowhead=none"
            linhas.append(
                f"  {classe.__name__} -> {alvo.__name__} "
                f'[{seta}, xlabel="{campo.name}", taillabel="*", headlabel="1"];'
            )
    linhas.append("}")
    return "\n".join(linhas)


if __name__ == "__main__":
    dot = gerar_dot()
    subprocess.run(
        ["dot", "-Tpng", "-Gdpi=130", "-o", str(RAIZ / "diagrama-classes.png")],
        input=dot.encode(),
        check=True,
    )
    print(f"Gerado: {RAIZ / 'diagrama-classes.png'}")
