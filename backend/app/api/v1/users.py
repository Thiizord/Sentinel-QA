"""Rotas de gestão de usuários (v1).

Cobre a listagem e o detalhe de usuários, protegidos pela permissão global
`user:read`, além do perfil próprio (`GET /users/me`) e do CRUD administrativo
(criação, atualização e desativação), todos restritos a admin no RBAC global.

A desativação é soft delete: `is_active=False` e incremento de
`token_version`. Nenhum hard delete é exposto.

Todo evento sensível é registrado no log de auditoria append-only (IAM-10).
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import UserCreateRequest, UserResponse, UserUpdateRequest
from app.services import users as users_service
from app.services.audit import log_event

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission("user:read")),
):
    """Lista todos os usuários da plataforma.

    Exige a permissão global `user:read`, que no RBAC global pertence apenas
    ao papel admin. Sem paginação no MVP.

    A resposta não inclui password_hash nem token_version.
    """
    result = await db.execute(select(User).order_by(User.created_at))
    return list(result.scalars().all())


# A rota /me precisa vir antes de /{user_id}: o FastAPI casa as rotas na
# ordem de declaração, e /me seria interpretado como um UUID inválido.
@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Devolve o perfil do usuário autenticado.

    Exige apenas autenticação: qualquer usuário logado acessa o próprio
    perfil. A resposta não inclui password_hash nem token_version.
    """
    return current_user


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission("user:read")),
):
    """Detalhe de um usuário.

    Exige a permissão global `user:read` (admin no RBAC global). Usuário
    inexistente devolve 404.
    """
    user = await users_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    request: Request,
    data: UserCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("user:create")),
):
    """Cria um usuário com a senha inicial definida pelo admin.

    Exige a permissão global `user:create` (admin no RBAC global).
    Email duplicado devolve 409 e senha inválida devolve 422.
    """
    try:
        user = await users_service.create_user(db, data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from exc

    await log_event(
        "user.created",
        "allowed",
        actor_user=current_user,
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        detail={"created_email": user.email, "created_role": user.role},
    )
    return user


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    request: Request,
    data: UserUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("user:update")),
):
    """Atualiza name, email e/ou role de um usuário.

    Exige a permissão global `user:update` (admin no RBAC global). A senha
    não é alterável por esta rota. Rebaixar o último admin ativo devolve 422.
    """
    user = await users_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    try:
        updated, role_change = await users_service.update_user(db, user, data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        ) from exc

    await log_event(
        "user.updated",
        "allowed",
        actor_user=current_user,
        resource_type="user",
        resource_id=updated.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        detail={
            "fields_changed": [
                field
                for field in ("name", "email", "role")
                if getattr(data, field) is not None
            ]
        },
    )

    if role_change is not None:
        await log_event(
            "user.role_changed",
            "allowed",
            actor_user=current_user,
            resource_type="user",
            resource_id=updated.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            detail={"from": role_change["from"], "to": role_change["to"]},
        )

    return updated


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("user:delete")),
):
    """Desativa um usuário (soft delete).

    Exige a permissão global `user:delete` (admin no RBAC global). A conta é
    marcada como inativa e seus tokens são invalidados; o registro não é
    removido, preservando a trilha de auditoria.

    Um admin não pode desativar a própria conta (400) e um usuário já
    inativo devolve 409.
    """
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate yourself",
        )

    user = await users_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=409, detail="User already deactivated")

    await users_service.deactivate_user(db, user)

    await log_event(
        "user.deactivated",
        "allowed",
        actor_user=current_user,
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        detail={"email": user.email, "role": user.role},
    )
    return None
