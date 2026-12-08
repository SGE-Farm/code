from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import redirect, render

# Ações de inativar, reativar e excluir: confirmação por GET, execução por POST.

ACOES = {
    "inativar": {
        "titulo": "Inativar",
        "pergunta": "Deseja inativar {artigo} {nome} “{obj}”? O registro deixará de aparecer nas listagens padrão, mas o histórico será preservado.",
        "sucesso": "{Nome} “{obj}” inativad{genero} com sucesso.",
        "botao": "btn-custom-warning",
    },
    "reativar": {
        "titulo": "Reativar",
        "pergunta": "Deseja reativar {artigo} {nome} “{obj}”?",
        "sucesso": "{Nome} “{obj}” reativad{genero} com sucesso.",
        "botao": "btn-custom-secondary",
    },
    "excluir": {
        "titulo": "Excluir",
        "pergunta": "Deseja excluir definitivamente {artigo} {nome} “{obj}”? Esta operação não pode ser desfeita.",
        "sucesso": "{Nome} “{obj}” excluíd{genero} com sucesso.",
        "botao": "btn-custom-danger",
    },
}


def confirmar_acao(request, obj, acao, *, nome, genero, url_detalhe, url_lista):
    """Executa inativar/reativar/excluir em `obj` após confirmação.

    `nome` é o nome do tipo de registro (ex.: "produto") e `genero` é "o" ou "a".
    """
    config = ACOES[acao]
    textos = {
        "artigo": genero,
        "nome": nome,
        "Nome": nome.capitalize(),
        "genero": genero,
        "obj": obj,
    }

    if request.method == "POST":
        if acao == "inativar":
            obj.inativar()
        elif acao == "reativar":
            obj.reativar()
        else:
            try:
                obj.delete()
            except ProtectedError:
                messages.error(
                    request,
                    f"Não é possível excluir {genero} {nome} “{obj}” porque há registros "
                    f"vinculados a el{'e' if genero == 'o' else 'a'}. "
                    "Inative o registro para preservar o histórico.",
                )
                return redirect(url_detalhe)
            messages.success(request, config["sucesso"].format(**textos))
            return redirect(url_lista)
        messages.success(request, config["sucesso"].format(**textos))
        return redirect(url_detalhe)

    return render(
        request,
        "core/confirmar.html",
        {
            "titulo": f"{config['titulo']} {nome}",
            "mensagem": config["pergunta"].format(**textos),
            "botao": config["titulo"],
            "botao_classe": config["botao"],
            "url_cancelar": url_detalhe,
        },
    )

