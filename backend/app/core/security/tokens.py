"""Refresh tokens opacos: geração e hash para persistência.

O refresh token é uma sequência aleatória de 32 bytes (43 caracteres em base
64 URL-safe) que só o cliente conhece. O banco guarda apenas o hash SHA-256
do token (64 caracteres hexadecimais): um vazamento do banco não permite
forjar sessões.

O token em si nunca é registrado em log nem devolvido a partir do banco.
"""

import hashlib
import secrets

# Tamanho da entropia do refresh token, em bytes.
REFRESH_TOKEN_BYTES = 32


def generate_refresh_token() -> str:
    """Gera um refresh token opaco de 32 bytes aleatórios (~43 caracteres)."""
    return secrets.token_urlsafe(REFRESH_TOKEN_BYTES)


def hash_refresh_token(raw: str) -> str:
    """Calcula o hash SHA-256 hexadecimal (64 caracteres) do refresh token.

    Args:
        raw: o refresh token em texto plano, como recebido do cliente.

    Returns:
        Digest hexadecimal de 64 caracteres, seguro para persistência.
    """
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
