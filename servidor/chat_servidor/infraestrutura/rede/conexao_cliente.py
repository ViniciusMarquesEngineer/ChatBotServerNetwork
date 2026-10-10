"""Uma conexão com um cliente: cada cliente conectado tem a sua thread."""

import logging
import socket
import threading
from typing import Callable, Optional

from .protocolo import (ERRO, TAMANHO_MAXIMO_PACOTE, ProtocoloInvalido,
                        codificar, decodificar)

registro = logging.getLogger(__name__)


class ConexaoCliente(threading.Thread):
    """Lê pacotes de UM cliente e os entrega ao serviço por meio de um callback.

    Esta classe só cuida de bytes e sockets: não conhece regras do chat nem banco.
    """

    def __init__(self, soquete: socket.socket, endereco: tuple,
                 ao_receber_pacote: Callable, ao_desconectar: Callable):
        super().__init__(name=f"cliente-{endereco[0]}:{endereco[1]}", daemon=True)
        self._soquete = soquete
        self.endereco = endereco
        self._ao_receber_pacote = ao_receber_pacote
        self._ao_desconectar = ao_desconectar
        self._trava_envio = threading.Lock()  # evita duas threads escreverem ao mesmo tempo
        self._ativa = True
        # Preenchido pelo serviço quando o login é aceito (None = ainda não autenticado)
        self.usuario: Optional[str] = None

    @property
    def ativa(self) -> bool:
        return self._ativa

    def run(self) -> None:
        """Laço da thread: lê uma linha por vez até o cliente sair ou a conexão cair."""
        registro.info("Cliente conectado: %s", self.endereco)
        try:
            leitor = self._soquete.makefile("rb")
            while self._ativa:
                linha = leitor.readline(TAMANHO_MAXIMO_PACOTE)
                if not linha:
                    break  # o cliente fechou a conexão
                if not linha.endswith(b"\n"):
                    registro.warning("Pacote grande demais de %s, encerrando", self.endereco)
                    break
                self._processar_linha(linha)
        except OSError as erro:
            registro.info("Conexão com %s caiu: %s", self.endereco, erro)
        finally:
            self.fechar()
            self._ao_desconectar(self)  # o serviço atualiza presença etc.
            registro.info("Cliente desconectado: %s", self.endereco)

    def _processar_linha(self, linha: bytes) -> None:
        """Decodifica a linha e a entrega ao serviço, sem deixar um erro derrubar a thread."""
        try:
            tipo, dados = decodificar(linha)
            self._ao_receber_pacote(self, tipo, dados)
        except ProtocoloInvalido as erro:
            self.enviar(ERRO, {"mensagem": str(erro)})
        except Exception:  # falha inesperada nas regras: registra e segue atendendo
            registro.exception("Erro ao tratar pacote de %s", self.endereco)
            self.enviar(ERRO, {"mensagem": "Erro interno do servidor"})

    def enviar(self, tipo: str, dados: dict) -> bool:
        """Envia um evento ao cliente. Devolve False se a conexão falhou."""
        if not self._ativa:
            return False
        try:
            with self._trava_envio:
                self._soquete.sendall(codificar(tipo, dados))
            return True
        except OSError:
            self.fechar()
            return False

    def fechar(self) -> None:
        """Fecha o socket (pode ser chamado várias vezes)."""
        self._ativa = False
        try:
            self._soquete.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._soquete.close()
