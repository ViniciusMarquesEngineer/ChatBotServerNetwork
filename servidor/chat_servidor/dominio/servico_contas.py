"""Regras de contas: registro e autenticação."""

import re

from . import senhas
from ..infraestrutura.persistencia.repositorio_usuarios import RepositorioUsuarios

PADRAO_NOME = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
TAMANHO_MINIMO_SENHA = 4


class ServicoContas:
    def __init__(self, repositorio_usuarios: RepositorioUsuarios):
        self._usuarios = repositorio_usuarios

    def registrar(self, nome_usuario: str, senha: str) -> tuple[bool, str]:
        """Cria a conta. Devolve (sucesso, mensagem para o usuário)."""
        if not PADRAO_NOME.match(nome_usuario):
            return False, "Nome de usuário deve ter de 3 a 30 letras, números, '_', '.' ou '-'"
        if len(senha) < TAMANHO_MINIMO_SENHA:
            return False, f"A senha deve ter ao menos {TAMANHO_MINIMO_SENHA} caracteres"

        sal, hash_da_senha = senhas.gerar_hash(senha)
        if not self._usuarios.criar(nome_usuario, sal, hash_da_senha):
            return False, "Esse nome de usuário já está em uso"
        return True, "Registro feito com sucesso"

    def autenticar(self, nome_usuario: str, senha: str) -> bool:
        """True se o usuário existe e a senha confere."""
        conta = self._usuarios.buscar(nome_usuario)
        if conta is None:
            return False
        return senhas.conferir(senha, conta["sal"], conta["senha_hash"])

    def existe(self, nome_usuario: str) -> bool:
        return self._usuarios.buscar(nome_usuario) is not None

    def listar_usuarios(self) -> list[str]:
        return self._usuarios.listar_nomes()
