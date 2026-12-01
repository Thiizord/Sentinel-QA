"""Dependencies reutilizáveis de autenticação e de autorização.

`get_current_user` extrai o access token do header `Authorization: Bearer
<token>`, valida a assinatura e as claims, e devolve o usuário correspondente.

`require_roles` e `require_permission` são factories de dependency que
aplicam o RBAC global sobre o usuário já autenticado: devolvem 403 quando o
papel não tem o direito exigido.

Regras de acesso a projetos (require_project_access) pertencem à IAM-08 e não
são implementadas aqui.

Nenhum token, claim ou hash é registrado em log.
"""

import uuid
from collections.abc import Callable, Coroutine

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security.jwt import decode_access_token
from app.core.security.permissions import has_permission
from app.models.user import User

# auto_error=False: as respostas de falha são 401 (com WWW-Authenticate),
# nunca 403. A validação do token é feita explicitamente abaixo.
security = HTTPBearer(auto_error=False)

_AUTH_HEADERS = {"WWW-Authenticate": "Bearer"}


def _unauthorized(detail: str) -> HTTPException:
    """Monta o HTTPException 401 usado em todas as falhas de autenticação."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers=_AUTH_HEADERS,
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolve o usuário autenticado a partir do access token Bearer.

    O token é validado (assinatura, algoritmo, emissor, audiência e
    expiração) e confrontado com o estado da conta: o usuário precisa existir,
    estar ativo e a claim "tv" precisa ser igual ao token_version atual no
    banco — o que permite revogação em massa (logout global, troca de senha,
    desativação).

    Levanta:
    - HTTPException 401: em qualquer falha (header ausente ou malformado,
      token inválido/expirado, tipo de token incorreto, payload inválido,
      usuário inexistente, usuário inativo ou token revogado).
    """
    if credentials is None:
        raise _unauthorized("Not authenticated")

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid or expired token")
    except ValueError:
        raise _unauthorized("Invalid token type")

    sub = payload.get("sub")
    if not sub:
        raise _unauthorized("Invalid token payload")

    # A claim "tv" é exigida antes de qualquer consulta ao banco: um token
    # emitido sem ela é inválido por si só (não comprova a versão do token
    # do usuário) e deve ser recusado mesmo que o "sub" não identifique
    # ninguém.
    token_version = payload.get("tv")
    if token_version is None:
        raise _unauthorized("Token has been revoked")

    try:
        user_id = uuid.UUID(str(sub))
    except ValueError:
        raise _unauthorized("Invalid token payload")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise _unauthorized("User not found")

    if not user.is_active:
        raise _unauthorized("User is inactive")

    if token_version != user.token_version:
        raise _unauthorized("Token has been revoked")

    return user


def require_roles(
    *roles: str,
) -> Callable[..., Coroutine[None, None, User]]:
    """Cria uma dependency que exige um dos papéis informados.

    A autenticação é feita por get_current_user: usuário não autenticado
    recebe 401 e usuário autenticado sem o papel exigido recebe 403.

    Args:
        *roles: papéis globais aceitos (admin, manager, viewer).

    Returns:
        Dependency que devolve o User autenticado.
    """

    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role",
            )
        return current_user

    return checker


def require_permission(
    permission: str,
) -> Callable[..., Coroutine[None, None, User]]:
    """Cria uma dependency que exige uma permissão global.

    A autenticação é feita por get_current_user: usuário não autenticado
    recebe 401 e usuário autenticado sem a permissão recebe 403.

    Args:
        permission: identificador da permissão, conforme o catálogo em
            app.core.security.permissions.

    Returns:
        Dependency que devolve o User autenticado.
    """

    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if not has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return checker
