"""Ponto de partida do servidor: monta as peças (de baixo para cima) e liga tudo."""

import logging
import time

from chat_servidor.configuracao import Configuracao
from chat_servidor.dominio.servico_chat import ServicoChat
from chat_servidor.dominio.servico_contas import ServicoContas
from chat_servidor.infraestrutura.persistencia.banco_de_dados import BancoDeDados
from chat_servidor.infraestrutura.persistencia.repositorio_mensagens import RepositorioMensagens
from chat_servidor.infraestrutura.persistencia.repositorio_usuarios import RepositorioUsuarios
from chat_servidor.infraestrutura.rede.servidor_tcp import ServidorTCP


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(threadName)s] %(levelname)s %(name)s: %(message)s")
    configuracao = Configuracao.do_ambiente()

    # 1) Infraestrutura de persistência
    banco = BancoDeDados(configuracao.banco_host, configuracao.banco_porta,
                         configuracao.banco_usuario, configuracao.banco_senha,
                         configuracao.banco_nome)
    banco.inicializar()
    repositorio_usuarios = RepositorioUsuarios(banco)
    repositorio_mensagens = RepositorioMensagens(banco)

    # 2) Serviço (regras do chat)
    servico_contas = ServicoContas(repositorio_usuarios)
    servico_chat = ServicoChat(servico_contas, repositorio_mensagens)

    # 3) Infraestrutura de rede: recebe os callbacks do serviço (a rede não importa o serviço)
    servidor = ServidorTCP(configuracao.host, configuracao.porta,
                           servico_chat.tratar_pacote, servico_chat.ao_desconectar)
    servidor.iniciar()

    try:
        while True:  # a thread principal só espera; o trabalho é das outras threads
            time.sleep(1)
    except KeyboardInterrupt:
        logging.info("Encerrando o servidor...")
    finally:
        servidor.parar()


if __name__ == "__main__":
    main()
