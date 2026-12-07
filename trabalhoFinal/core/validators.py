import re

from django.core.exceptions import ValidationError

from usuarios.models import validar_cpf as _cpf_valido

_FORMATO_CNPJ = re.compile(r"^[A-Z0-9]{12}[0-9]{2}$")


def normalizar_documento(valor):
    """Remove máscara e formatação (pontos, barras, hífens, espaços) do documento."""
    return re.sub(r"[^0-9A-Za-z]", "", valor or "").upper()


def validar_cpf(valor):
    """Aceita CPF com 11 dígitos (com ou sem máscara)."""
    cpf = normalizar_documento(valor)
    if not cpf.isdigit() or not _cpf_valido(cpf):
        raise ValidationError("CPF inválido.", code="cpf_invalido")


def _cnpj_formato_valido(cnpj):
    # Formato alfanumérico: 12 caracteres alfanuméricos + 2 dígitos verificadores.
    return bool(_FORMATO_CNPJ.match(cnpj)) and cnpj != cnpj[0] * 14


def validar_cpf_cnpj(valor):
    """Aceita CPF (11 dígitos) ou CNPJ (14 caracteres, numérico ou alfanumérico)."""
    documento = normalizar_documento(valor)
    if len(documento) == 11:
        validar_cpf(documento)
        return
    if len(documento) == 14 and _cnpj_formato_valido(documento):
        return
    raise ValidationError(
        "Informe um CPF (11 dígitos) ou CNPJ (14 caracteres) válido.",
        code="documento_invalido",
    )

