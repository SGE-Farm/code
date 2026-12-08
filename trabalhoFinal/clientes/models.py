from django.core.exceptions import ValidationError
from django.db import models

from core.validators import normalizar_documento, validar_cpf
from usuarios.models import Pessoa


class Cliente(Pessoa):
    # Redefine o CPF herdado de Pessoa para torná-lo único entre os clientes.
    # Armazenado sem máscara (11 dígitos), como no módulo de usuários.
    cpf = models.CharField(
        "CPF",
        max_length=11,
        unique=True,
        error_messages={"unique": "Já existe um cliente com este CPF."},
    )
    telefone = models.CharField("telefone", max_length=20)
    endereco = models.CharField("endereço", max_length=255, blank=True)
    status = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def __str__(self):
        return self.nome

    def clean(self):
        # Substitui Pessoa.clean(): o e-mail já é validado pelo EmailField, e
        # validar os dois aqui duplicaria as mensagens de erro nos formulários.
        self.email = (self.email or "").strip().lower()
        self.cpf = normalizar_documento(self.cpf)
        try:
            validar_cpf(self.cpf)
        except ValidationError as erro:
            raise ValidationError({"cpf": erro.messages})

    def save(self, *args, **kwargs):
        self.cpf = normalizar_documento(self.cpf)
        super().save(*args, **kwargs)

    def inativar(self):
        self.status = False
        self.save(update_fields=["status"])

    def reativar(self):
        self.status = True
        self.save(update_fields=["status"])
