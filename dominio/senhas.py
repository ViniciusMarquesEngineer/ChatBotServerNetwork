"""Hash de senhas (PBKDF2 com sal). Nunca guardamos a senha em texto puro."""

import hashlib
import hmac
import secrets

ITERACOES = 200_000


def gerar_hash(senha: str) -> tuple[str, str]:
    """Devolve (sal, hash), ambos em hexadecimal, para gravar no banco."""
    sal = secrets.token_hex(16)
    return sal, _calcular(senha, sal)


def conferir(senha: str, sal: str, hash_guardado: str) -> bool:
    """Verifica se a senha digitada gera o mesmo hash guardado."""
    return hmac.compare_digest(_calcular(senha, sal), hash_guardado)


def _calcular(senha: str, sal: str) -> str:
    derivado = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"),
                                   bytes.fromhex(sal), ITERACOES)
    return derivado.hex()
