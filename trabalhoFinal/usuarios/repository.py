"""Compatibilidade temporária.

O template usa ORM do Django diretamente. Este arquivo é mantido apenas para
evitar quebra de importações antigas e será removido quando não houver mais uso.
"""

from .models import Usuario


def buscar_usuario_por_email(email: str):
    return Usuario.objects.filter(email__iexact=email).first()


def buscar_usuario_por_id(usuario_id: int):
    return Usuario.objects.filter(pk=usuario_id).first()
