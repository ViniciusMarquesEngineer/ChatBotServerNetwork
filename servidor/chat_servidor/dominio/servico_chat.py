"""Regras do chat: login, presença, roteamento de mensagens, digitação e fila offline.

É a camada do meio: usa a rede (para falar com os clientes) e a persistência
(por meio dos repositórios), mas nenhuma das duas conhece este arquivo.
"""

import logging
import threading
import time
from typing import Optional

from .servico_contas import ServicoContas
from ..infraestrutura.persistencia.repositorio_mensagens import RepositorioMensagens
from ..infraestrutura.rede.conexao_cliente import ConexaoCliente
from ..infraestrutura.rede.protocolo import (
    AVISO_DIGITACAO, ENTREGA_MENSAGEM, ERRO, FILA_OFFLINE, FIM_DIGITACAO,
    INICIO_DIGITACAO, LISTA_CONTATOS, MENSAGEM, MUDANCA_PRESENCA, PEDIDO_ACESSO,
    REGISTRO, RESPOSTA_ACESSO, RESPOSTA_REGISTRO, dados_mensagem, dados_resposta)

registro = logging.getLogger(__name__)


class ServicoChat:
    def __init__(self, servico_contas: ServicoContas, repositorio_mensagens: RepositorioMensagens):
        self._contas = servico_contas
        self._mensagens = repositorio_mensagens
        # usuário -> conexão, de quem está online agora
        self._online: dict[str, ConexaoCliente] = {}
        # Protege o dicionário acima E garante que "entregar na hora ou guardar na fila"
        # nunca corra junto com o login de quem está reconectando (senão a mensagem se perde).
        self._trava = threading.RLock()
        # Para cada tipo de evento do cliente, qual método trata
        self._tratadores = {
            REGISTRO: self._tratar_registro,
            PEDIDO_ACESSO: self._tratar_acesso,
            MENSAGEM: self._tratar_mensagem,
            INICIO_DIGITACAO: lambda con, dados: self._encaminhar_digitacao(con, dados, True),
            FIM_DIGITACAO: lambda con, dados: self._encaminhar_digitacao(con, dados, False),
        }

    # ------------------------------------------------------------------
    # Pontos de entrada (callbacks entregues ao ServidorTCP)
    # ------------------------------------------------------------------
    def tratar_pacote(self, conexao: ConexaoCliente, tipo: str, dados: dict) -> None:
        """Recebe um evento de um cliente e chama o tratador certo."""
        tratador = self._tratadores.get(tipo)
        if tratador is None:
            conexao.enviar(ERRO, {"mensagem": f"Evento desconhecido: {tipo}"})
            return
        # Só registro e login são permitidos sem estar autenticado
        if conexao.usuario is None and tipo not in (REGISTRO, PEDIDO_ACESSO):
            conexao.enviar(ERRO, {"mensagem": "Faça login antes de usar o chat"})
            return
        tratador(conexao, dados)

    def ao_desconectar(self, conexao: ConexaoCliente) -> None:
        """Um cliente saiu (ou caiu): remove-o dos online e avisa os outros."""
        with self._trava:
            usuario = conexao.usuario
            if usuario and self._online.get(usuario) is conexao:
                del self._online[usuario]
                self._avisar_presenca(usuario, online=False)

    # ------------------------------------------------------------------
    # Registro e login
    # ------------------------------------------------------------------
    def _tratar_registro(self, conexao: ConexaoCliente, dados: dict) -> None:
        sucesso, mensagem = self._contas.registrar(
            str(dados.get("usuario", "")), str(dados.get("senha", "")))
        conexao.enviar(RESPOSTA_REGISTRO, dados_resposta(sucesso, mensagem))

    def _tratar_acesso(self, conexao: ConexaoCliente, dados: dict) -> None:
        usuario = str(dados.get("usuario", ""))
        senha = str(dados.get("senha", ""))

        if conexao.usuario is not None:
            conexao.enviar(RESPOSTA_ACESSO, dados_resposta(False, "Esta conexão já está autenticada"))
            return
        if not self._contas.autenticar(usuario, senha):
            conexao.enviar(RESPOSTA_ACESSO, dados_resposta(False, "Usuário ou senha inválidos"))
            return

        with self._trava:
            if usuario in self._online:
                conexao.enviar(RESPOSTA_ACESSO,
                               dados_resposta(False, "Este usuário já está online em outro lugar"))
                return
            conexao.usuario = usuario
            conexao.enviar(RESPOSTA_ACESSO, dados_resposta(True, "Acesso autorizado"))
            conexao.enviar(LISTA_CONTATOS, {"contatos": self._montar_lista_contatos(usuario)})
            self._entregar_fila_offline(conexao)
            # Só passa a "online" depois de esvaziar a fila: mensagens que chegarem
            # durante o login esperam a trava e serão entregues na hora, na ordem certa.
            self._online[usuario] = conexao
            self._avisar_presenca(usuario, online=True)
        registro.info("Usuário autenticado: %s", usuario)

    def _montar_lista_contatos(self, usuario: str) -> list[dict]:
        """Todos os usuários cadastrados (menos o próprio), cada um com sua presença."""
        return [{"usuario": nome, "online": nome in self._online}
                for nome in self._contas.listar_usuarios() if nome != usuario]

    # ------------------------------------------------------------------
    # Mensagens
    # ------------------------------------------------------------------
    def _tratar_mensagem(self, conexao: ConexaoCliente, dados: dict) -> None:
        destinatario = str(dados.get("destinatario", ""))
        texto = str(dados.get("texto", "")).strip()
        if not texto:
            return
        if not self._contas.existe(destinatario):
            conexao.enviar(ERRO, {"mensagem": f"Usuário '{destinatario}' não existe"})
            return

        # O remetente vem da sessão autenticada, nunca do pacote (evita se passar por outro)
        timestamp = int(dados.get("timestamp") or time.time() * 1000)
        pacote = dados_mensagem(conexao.usuario, destinatario, timestamp, texto)

        with self._trava:
            destino = self._online.get(destinatario)
            # Online: encaminha na hora. Offline (ou envio falhou): vai para a fila no banco.
            if destino is not None and destino.enviar(ENTREGA_MENSAGEM, pacote):
                return
            self._mensagens.guardar(conexao.usuario, destinatario, timestamp, texto)

    def _entregar_fila_offline(self, conexao: ConexaoCliente) -> None:
        """Envia as mensagens retidas e só as apaga da fila se o envio deu certo."""
        pendentes = self._mensagens.listar_pendentes(conexao.usuario)
        if not pendentes:
            return
        pacotes = [dados_mensagem(m["remetente"], m["destinatario"], m["enviado_em"], m["texto"])
                   for m in pendentes]
        if conexao.enviar(FILA_OFFLINE, {"mensagens": pacotes}):
            self._mensagens.remover([m["id"] for m in pendentes])

    # ------------------------------------------------------------------
    # Digitação e presença
    # ------------------------------------------------------------------
    def _encaminhar_digitacao(self, conexao: ConexaoCliente, dados: dict, digitando: bool) -> None:
        """Repassa o aviso 'fulano está digitando' ao destinatário, se estiver online."""
        destino = self._conexao_de(str(dados.get("destinatario", "")))
        if destino is not None:
            destino.enviar(AVISO_DIGITACAO, {"usuario": conexao.usuario, "digitando": digitando})

    def _avisar_presenca(self, usuario: str, online: bool) -> None:
        """Informa a todos os outros usuários online que `usuario` entrou ou saiu."""
        with self._trava:
            demais = [con for nome, con in self._online.items() if nome != usuario]
        for conexao in demais:
            conexao.enviar(MUDANCA_PRESENCA, {"usuario": usuario, "online": online})

    def _conexao_de(self, usuario: str) -> Optional[ConexaoCliente]:
        with self._trava:
            return self._online.get(usuario)
