"""Comandos SQL da fila offline (mensagens para quem não estava conectado)."""

from .banco_de_dados import BancoDeDados


class RepositorioMensagens:
    def __init__(self, banco: BancoDeDados):
        self._banco = banco

    def guardar(self, remetente: str, destinatario: str, enviado_em: int, texto: str) -> None:
        """Coloca uma mensagem na fila do destinatário."""
        with self._banco.cursor() as cursor:
            cursor.execute(
                "INSERT INTO mensagens_pendentes (remetente, destinatario, enviado_em, texto) "
                "VALUES (%s, %s, %s, %s)",
                (remetente, destinatario, enviado_em, texto))

    def listar_pendentes(self, destinatario: str) -> list[dict]:
        """Mensagens retidas para o destinatário, da mais antiga para a mais nova."""
        with self._banco.cursor() as cursor:
            cursor.execute(
                "SELECT id, remetente, destinatario, enviado_em, texto "
                "FROM mensagens_pendentes WHERE destinatario = %s ORDER BY id",
                (destinatario,))
            return cursor.fetchall()

    def remover(self, ids: list[int]) -> None:
        """Apaga da fila as mensagens já entregues."""
        if not ids:
            return
        marcadores = ", ".join(["%s"] * len(ids))
        with self._banco.cursor() as cursor:
            cursor.execute(f"DELETE FROM mensagens_pendentes WHERE id IN ({marcadores})", ids)
