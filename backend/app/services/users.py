"""Service layer de gestão de usuários.

Operações de CRUD usadas pelas rotas administrativas (IAM-11): criação,
consulta, atualização e desativação (soft delete) de usuários.

A desativação nunca remove a linha: marca `is_active=False` e incrementa
`token_version`, o que invalida em massa os access tokens já emitidos. Isso é
coerente com a restrição `ON DELETE RESTRICT` de `audit_log.actor_user_id`:
usuários com registro de auditoria não podem ser removidos por hard delete.

Nenhuma senha ou hash é retornado por estas funções.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.password import hash_password
from app.models.user import User
from app.schemas.user import UserCreateRequest, UserUpdateRequest


async def create_user(db: AsyncSession, data: UserCreateRequest) -> User:
    """Cria um usuário com a senha inicial definida pelo admin.

    O email é normalizado (lowercase + strip) e a unicidade é garantida pela
    constraint UNIQUE do banco.

    Levanta:
    - ValueError: se a senha exceder 72 bytes em UTF-8 (levantado por
      hash_password). O router converte em HTTP 422.
    - IntegrityError: se o email já existir. O router converte em HTTP 409.
    """
    hashed = hash_password(data.password)

    user = User(
        email=data.email.lower().strip(),
        password_hash=hashed,
        name=data.name.strip(),
        role=data.role,
        is_active=True,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def get_user_by_id(db: AsyncSession, user_id: UUID) -> User | None:
    """Busca um usuário pelo id.

    Returns:
        O User quando existe, ou None.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def update_user(
    db: AsyncSession,
    user: User,
    data: UserUpdateRequest,
) -> tuple[User, dict[str, Any] | None]:
    """Atualiza os campos informados em `data`.

    Campos ausentes (None) são mantidos como estão. A senha nunca é alterada
    por esta função.

    Levanta:
    - ValueError: se o usuário for o último admin ativo e o papel solicitado
      for diferente de admin. O router converte em HTTP 422.
    - IntegrityError: se o novo email já pertencer a outro usuário. O router
      converte em HTTP 409.

    Returns:
        Tupla (usuário atualizado, role_change). `role_change` é None quando o
        papel não mudou, ou {"from": ..., "to": ...} quando mudou.
    """
    role_change: dict[str, Any] | None = None

    if data.role is not None and data.role != user.role:
        # Rebaixar um admin exige que exista outro admin ativo no sistema.
        if user.role == "admin":
            count = await db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "admin",
                    User.is_active.is_(True),
                    User.id != user.id,
                )
            )
            if count == 0:
                raise ValueError("cannot demote the last active admin")

        role_change = {"from": user.role, "to": data.role}
        user.role = data.role

    if data.email is not None:
        user.email = data.email.lower().strip()
    if data.name is not None:
        user.name = data.name.strip()

    await db.commit()
    await db.refresh(user)
    return user, role_change


async def deactivate_user(db: AsyncSession, user: User) -> None:
    """Desativa o usuário (soft delete).

    Define `is_active=False` e incrementa `token_version`, invalidando todos
    os access tokens já emitidos para o usuário. A linha não é removida.
    """
    user.is_active = False
    user.token_version = user.token_version + 1
    await db.commit()
