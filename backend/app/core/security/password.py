"""Hash de senha com bcrypt e validação do limite de 72 bytes.

Esta tarefa (IAM-02) implementa apenas o hashing de senhas: nenhum endpoint,
schema Pydantic, JWT, refresh token ou RBAC é criado aqui. A validação de
senha no formato HTTP/422 vem na IAM-04.

Usa a biblioteca `bcrypt` diretamente (NÃO passlib, que está abandonada e é
incompatível com bcrypt >= 4.1).

Regras:
- Senhas com mais de 72 bytes em UTF-8 são rejeitadas explicitamente, nunca
  truncadas silenciosamente (o bcrypt ignora bytes além do 72º, o que criaria
  senhas equivalentes distintas na prática).
- Nenhuma senha, hash ou salt é registrado em log ou exposto em mensagens.
"""

import bcrypt

from app.core.config import settings

# O bcrypt considera no máximo 72 bytes da senha; o excedente seria ignorado.
MAX_PASSWORD_BYTES = 72


def _encode(password: str) -> bytes:
    """Codifica a senha em UTF-8, validando o limite de 72 bytes do bcrypt."""
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError(
            f"password exceeds {MAX_PASSWORD_BYTES} bytes when UTF-8 encoded"
        )
    return encoded


def hash_password(plain: str) -> str:
    """Gera o hash bcrypt de uma senha em texto plano.

    Levanta ValueError se a senha for vazia ou exceder 72 bytes em UTF-8.
    """
    if not plain:
        raise ValueError("password must not be empty")

    encoded = _encode(plain)
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    return bcrypt.hashpw(encoded, salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Confere se a senha em texto plano corresponde ao hash informado.

    Retorna False (sem levantar exceção) para senha incorreta, senha acima de
    72 bytes ou hash malformado, para que o fluxo de login nunca derrube a
    requisição nem revele a causa da falha.
    """
    if not plain or not hashed:
        return False

    try:
        encoded = _encode(plain)
    except ValueError:
        return False

    try:
        return bcrypt.checkpw(encoded, hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def needs_rehash(hashed: str) -> bool:
    """Informa se o hash foi gerado com custo menor que o configurado.

    Retorna False se o formato do hash for irreconhecível.
    """
    if not hashed:
        return False

    parts = hashed.split("$")
    # Formato bcrypt: $2b$<custo>$<salt><hash>
    if len(parts) < 4 or not parts[1].startswith("2"):
        return False

    try:
        rounds = int(parts[2])
    except ValueError:
        return False

    return rounds < settings.bcrypt_rounds
