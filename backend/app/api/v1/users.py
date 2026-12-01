"""Rotas de gestão de usuários (v1).

Esta tarefa implementa apenas a listagem de usuários, protegida pela
permissão global `user:read` (restrita a admin no RBAC global).

CRUD de usuários (criação, alteração, remoção) e GET /users/me pertencem à
IAM-11 e não são implementados aqui. Auditoria de eventos pertence à IAM-10.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission("user:read")),
):
    """Lista todos os usuários da plataforma.

    Exige a permissão global `user:read`, que no RBAC global pertence apenas
    ao papel admin. Sem paginação no MVP; a IAM-11 pode adicionar.

    A resposta não inclui password_hash nem token_version.
    """
    result = await db.execute(select(User).order_by(User.created_at))
    return list(result.scalars().all())
