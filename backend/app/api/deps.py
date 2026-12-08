"""Dependencies reutilizáveis de autenticação e de autorização.

`get_current_user` extrai o access token do header `Authorization: Bearer
<token>`, valida a assinatura e as claims, e devolve o usuário correspondente.

`require_roles` e `require_permission` são factories de dependency que
aplicam o RBAC global sobre o usuário já autenticado: devolvem 403 quando o
papel não tem o direito exigido.

`require_project_access` aplica o RBAC por projeto: o admin global tem
acesso a qualquer projeto, enquanto manager e viewer só acessam os projetos
onde são membros. Projeto inexistente ou sem acesso resulta em 404 (e não
403), para não revelar a existência de um recurso a quem não tem acesso.

Nenhum token, claim ou hash é registrado em log.
"""

import uuid
from collections.abc import Callable, Coroutine

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security.jwt import decode_access_token
from app.core.security.permissions import has_permission
from app.models.membership import ProjectMember
from app.models.project import Project
from app.models.user import User
from app.services.audit import log_event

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

    async def checker(
        request: Request,
        current_user: User = Depends(get_current_user),
    ) -> User:
        if not has_permission(current_user.role, permission):
            await log_event(
                "access.denied",
                "denied",
                actor_user=current_user,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                detail={
                    "required_permission": permission,
                    "path": request.url.path,
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return checker


async def has_project_access(
    user: User,
    project_id: uuid.UUID,
    db: AsyncSession,
) -> bool:
    """Indica se o usuário pode acessar o projeto informado.

    - admin global: True (bypass em qualquer projeto).
    - manager/viewer: True apenas se existe associação em `project_members`.
    - demais papéis: False.

    Args:
        user: usuário autenticado.
        project_id: identificador do projeto.
        db: sessão assíncrona do banco.

    Returns:
        True quando o usuário tem acesso ao projeto.
    """
    if user.role == "admin":
        return True

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user.id,
        )
    )
    return result.scalar_one_or_none() is not None


def require_project_access() -> Callable[..., Coroutine[None, None, User]]:
    """Cria uma dependency que exige acesso ao projeto do path param.

    O path param deve ser `project_id`. Projeto inexistente ou sem acesso
    resultam em 404 — e não 403 — para não revelar a existência de um
    recurso a quem não tem acesso (ADR-002, requisito D-B).

    Returns:
        Dependency que devolve o User autenticado.
    """

    async def checker(
        request: Request,
        project_id: uuid.UUID,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        # Verificar se o projeto existe
        result = await db.execute(select(Project).where(Project.id == project_id))
        project = result.scalar_one_or_none()
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

        # Admin global tem bypass: o acesso é registrado para auditoria.
        if current_user.role == "admin":
            await log_event(
                "access.bypass",
                "allowed",
                actor_user=current_user,
                project_id=project_id,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                detail={
                    "reason": "admin_bypass",
                    "path": request.url.path,
                },
            )
            return current_user

        # Verificar acesso
        if not await has_project_access(current_user, project_id, db):
            await log_event(
                "access.denied",
                "denied",
                actor_user=current_user,
                project_id=project_id,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                detail={
                    "reason": "not_member",
                    "path": request.url.path,
                },
            )
            raise HTTPException(status_code=404, detail="Project not found")

        return current_user

    return checker
