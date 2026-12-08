"""Emissão e validação de access tokens JWT (HS256).

O access token é stateless: carrega a identidade (sub), o papel global
(role), o tipo do token (type), a versão do token (tv), um identificador
único (jti), os instantes de emissão (iat) e expiração (exp), o emissor
(iss) e a audiência (aud).

A validação é estrita: a lista de algoritmos aceitos é fixada em [HS256],
o que rejeita tokens com `alg=none` e também ataques de confusão de
algoritmo. Emissor e audiência são conferidos contra a configuração, e os
claims obrigatórios (`exp`, `iat`, `sub`, `iss`, `aud`) são exigidos.

O refresh token NÃO é um JWT: ele é opaco e vive em app/core/security/tokens.py.

Nenhum token, claim sensível ou segredo é registrado em log.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.core.config import settings

ALGORITHM = "HS256"


def create_access_token(user_id: str | uuid.UUID, role: str, token_version: int) -> str:
    """Cria um access token JWT para o usuário informado.

    Args:
        user_id: identificador do usuário (UUID ou sua representação textual).
        role: papel global do usuário (admin, manager ou viewer).
        token_version: versão do token do usuário. O valor é copiado para a
            claim "tv" e comparado com o banco por get_current_user, o que
            permite revogar em massa os tokens emitidos (logout global, troca
            de senha, desativação da conta).

    Returns:
        Token JWT assinado com HS256.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "tv": token_version,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(
            (now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()
        ),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Valida e decodifica um access token JWT.

    Levanta:
    - jwt.InvalidTokenError (e subclasses): token expirado
      (ExpiredSignatureError), assinatura inválida (InvalidSignatureError),
      algoritmo não permitido (InvalidAlgorithmError), emissor ou audiência
      divergentes (InvalidIssuerError, InvalidAudienceError), token malformado
      (DecodeError) ou claims obrigatórios ausentes (MissingRequiredClaimError).
    - ValueError: se o claim `type` não for "access" (por exemplo, um token
      de outro tipo apresentado como access token).

    Returns:
        O payload decodificado.
    """
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["exp", "iat", "sub", "iss", "aud"]},
    )
    if payload.get("type") != "access":
        raise ValueError("invalid token type")
    return payload
