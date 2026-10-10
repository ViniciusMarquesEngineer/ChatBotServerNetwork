"""Comandos SQL da tabela de usuários (contas)."""

from typing import Optional

import mysql.connector

from .banco_de_dados import BancoDeDados


class RepositorioUsuarios:
    def __init__(self, banco: BancoDeDados):
        self._banco = banco

    def criar(self, nome_usuario: str, sal: str, senha_hash: str) -> bool:
        """Grava uma conta nova. Devolve False se o nome já estiver em uso."""
        try:
            with self._banco.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO usuarios (nome_usuario, sal, senha_hash) VALUES (%s, %s, %s)",
                    (nome_usuario, sal, senha_hash))
            return True
        except mysql.connector.IntegrityError:  # violou o UNIQUE do nome
            return False

    def buscar(self, nome_usuario: str) -> Optional[dict]:
        """Devolve {nome_usuario, sal, senha_hash} ou None se não existir."""
        with self._banco.cursor() as cursor:
            cursor.execute(
                "SELECT nome_usuario, sal, senha_hash FROM usuarios WHERE nome_usuario = %s",
                (nome_usuario,))
            return cursor.fetchone()

    def listar_nomes(self) -> list[str]:
        """Nomes de todos os usuários cadastrados, em ordem alfabética."""
        with self._banco.cursor() as cursor:
            cursor.execute("SELECT nome_usuario FROM usuarios ORDER BY nome_usuario")
            return [linha["nome_usuario"] for linha in cursor.fetchall()]
