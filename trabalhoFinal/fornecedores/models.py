from django.db import models

from core.validators import normalizar_documento, validar_cpf_cnpj


class Fornecedor(models.Model):
    nome = models.CharField("nome", max_length=150)
    cnpj_cpf = models.CharField(
        "CNPJ/CPF",
        max_length=14,
        unique=True,
        validators=[validar_cpf_cnpj],
        error_messages={"unique": "Já existe um fornecedor com este CNPJ/CPF."},
    )
    telefone = models.CharField("telefone", max_length=20)
    email = models.EmailField("e-mail", blank=True)
    endereco = models.CharField("endereço", max_length=255)
    status = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "fornecedor"
        verbose_name_plural = "fornecedores"

    def __str__(self):
        return self.nome

    def clean(self):
        super().clean()
        self.cnpj_cpf = normalizar_documento(self.cnpj_cpf)

    def save(self, *args, **kwargs):
        self.cnpj_cpf = normalizar_documento(self.cnpj_cpf)
        super().save(*args, **kwargs)

    def inativar(self):
        self.status = False
        self.save(update_fields=["status"])

    def reativar(self):
        self.status = True
        self.save(update_fields=["status"])

    def listarCompras(self):
        # Depende do model Compra (Pessoa 1). Não utilizar nas telas desta implementação.
        return self.compras.all()

