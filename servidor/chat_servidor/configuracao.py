"""Configuração do servidor, lida de variáveis de ambiente (com valores padrão)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Configuracao:
    # Onde o servidor TCP escuta
    host: str
    porta: int
    # Como chegar no MySQL
    banco_host: str
    banco_porta: int
    banco_usuario: str
    banco_senha: str
    banco_nome: str

    @classmethod
    def do_ambiente(cls) -> "Configuracao":
        """Monta a configuração a partir das variáveis CHAT_*."""
        return cls(
            host=os.environ.get("CHAT_HOST", "0.0.0.0"),
            porta=int(os.environ.get("CHAT_PORTA", "5000")),
            banco_host=os.environ.get("CHAT_BD_HOST", "127.0.0.1"),
            banco_porta=int(os.environ.get("CHAT_BD_PORTA", "3306")),
            banco_usuario=os.environ.get("CHAT_BD_USUARIO", "root"),
            banco_senha=os.environ.get("CHAT_BD_SENHA", ""),
            banco_nome=os.environ.get("CHAT_BD_NOME", "chat"),
        )
