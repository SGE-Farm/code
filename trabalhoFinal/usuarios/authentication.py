from .session_auth import autenticar, encerrar_sessao, obter_usuario_autenticado

# módulo mantendo expiração obrigatória e verificação de usuário ativo.

__all__ = ["autenticar", "encerrar_sessao", "obter_usuario_autenticado"]
