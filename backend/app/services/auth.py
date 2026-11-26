"""Service layer de autenticação.

Esta tarefa implementa apenas o registro público de usuários. Login, emissão
de tokens, refresh e revogação pertencem à IAM-05.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.password import hash_password
from app.models.user import User
from app.schemas.auth import RegisterRequest


async def register_user(db: AsyncSession, data: RegisterRequest) -> User:
    """Cria um novo usuário com role=viewer.

    O email é normalizado (lowercase + strip) para evitar duplicatas por
    variação de caixa; a unicidade é garantida pela constraint UNIQUE do banco.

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
        role="viewer",
        is_active=True,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
