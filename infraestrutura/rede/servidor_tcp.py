"""Servidor TCP: aceita conexões e cria uma ConexaoCliente (thread) para cada uma."""

import logging
import socket
import threading
from typing import Callable

from .conexao_cliente import ConexaoCliente

registro = logging.getLogger(__name__)


class ServidorTCP:
    """Thread de escuta. Não sabe nada das regras do chat: só repassa os pacotes
    para os callbacks que o serviço informou."""

    def __init__(self, host: str, porta: int,
                 ao_receber_pacote: Callable, ao_desconectar: Callable):
        self._host = host
        self._porta = porta
        self._ao_receber_pacote = ao_receber_pacote
        self._ao_desconectar_servico = ao_desconectar
        self._soquete_escuta = None
        self._thread_escuta = None
        self._executando = False
        self._conexoes: set[ConexaoCliente] = set()
        self._trava_conexoes = threading.Lock()

    def iniciar(self) -> None:
        """Abre a porta e começa a aceitar clientes em uma thread própria."""
        self._soquete_escuta = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Permite reiniciar o servidor sem esperar a porta "esfriar"
        self._soquete_escuta.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._soquete_escuta.bind((self._host, self._porta))
        self._soquete_escuta.listen()
        self._executando = True
        self._thread_escuta = threading.Thread(
            target=self._aceitar_conexoes, name="escuta", daemon=True)
        self._thread_escuta.start()
        registro.info("Servidor escutando em %s:%d", self._host, self._porta)

    def _aceitar_conexoes(self) -> None:
        while self._executando:
            try:
                soquete_cliente, endereco = self._soquete_escuta.accept()
            except OSError:
                break  # o socket de escuta foi fechado em parar()
            # Detecta clientes que sumiram sem avisar (cabo desconectado, etc.)
            soquete_cliente.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            conexao = ConexaoCliente(soquete_cliente, endereco,
                                     self._ao_receber_pacote, self._conexao_encerrada)
            with self._trava_conexoes:
                self._conexoes.add(conexao)
            conexao.start()

    def _conexao_encerrada(self, conexao: ConexaoCliente) -> None:
        """Chamado pela thread do cliente ao terminar: esquece a conexão e avisa o serviço."""
        with self._trava_conexoes:
            self._conexoes.discard(conexao)
        self._ao_desconectar_servico(conexao)

    def parar(self) -> None:
        """Para de aceitar clientes e fecha as conexões abertas."""
        self._executando = False
        if self._soquete_escuta:
            self._soquete_escuta.close()
        with self._trava_conexoes:
            conexoes = list(self._conexoes)
        for conexao in conexoes:
            conexao.fechar()
