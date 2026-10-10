"""Acesso ao MySQL: cria o banco/tabelas e empresta conexões (pool) aos repositórios."""

import logging
from contextlib import contextmanager
from pathlib import Path

import mysql.connector
from mysql.connector import pooling

registro = logging.getLogger(__name__)

# esquema.sql fica na raiz do projeto (3 pastas acima deste arquivo)
CAMINHO_ESQUEMA = Path(__file__).resolve().parents[3] / "esquema.sql"


class BancoDeDados:
    """Só cuida da conexão com o MySQL. Os comandos SQL ficam nos repositórios."""

    def __init__(self, host: str, porta: int, usuario: str, senha: str, nome: str,
                 tamanho_pool: int = 16):
        self._parametros = dict(host=host, port=porta, user=usuario, password=senha,
                                charset="utf8mb4")
        self._nome = nome
        self._tamanho_pool = tamanho_pool
        self._pool = None

    def inicializar(self) -> None:
        """Cria o banco (se não existir), o pool de conexões e as tabelas."""
        self._criar_banco_se_necessario()
        self._pool = pooling.MySQLConnectionPool(
            pool_name="chat", pool_size=self._tamanho_pool,
            database=self._nome, **self._parametros)
        self._criar_tabelas()

    def _criar_banco_se_necessario(self) -> None:
        conexao = mysql.connector.connect(**self._parametros)
        try:
            cursor = conexao.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{self._nome}` "
                "CHARACTER SET utf8mb4")
            cursor.close()
        finally:
            conexao.close()

    def _criar_tabelas(self) -> None:
        """Executa cada comando do esquema.sql."""
        comandos = CAMINHO_ESQUEMA.read_text(encoding="utf-8").split(";")
        with self.cursor() as cursor:
            for comando in comandos:
                # ignora trechos vazios (ou só com comentários) após o último ';'
                linhas = [l for l in comando.splitlines() if not l.strip().startswith("--")]
                if "".join(linhas).strip():
                    cursor.execute("\n".join(linhas))
        registro.info("Banco '%s' pronto", self._nome)

    @contextmanager
    def cursor(self):
        """Empresta um cursor: confirma (commit) ao sair, desfaz (rollback) se der erro."""
        conexao = self._pool.get_connection()
        cursor = conexao.cursor(dictionary=True)
        try:
            yield cursor
            conexao.commit()
        except Exception:
            conexao.rollback()
            raise
        finally:
            cursor.close()
            conexao.close()  # devolve a conexão ao pool
