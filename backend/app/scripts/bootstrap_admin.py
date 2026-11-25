"""Bootstrap do primeiro admin. Idempotente. Não imprime senhas.

Com o registro público desabilitado por padrão (D-1 do ADR-002), o primeiro
usuário administrador precisa ser criado por um comando explícito e
determinístico, e não por auto-registro.

Uso (manualmente, dentro do container do backend):

    python -m app.scripts.bootstrap_admin

Requer ADMIN_EMAIL e ADMIN_PASSWORD definidos no ambiente. O script é
idempotente: executá-lo novamente com o mesmo email não cria duplicata e não
altera a senha já existente.

Exit codes:
- 0: admin criado ou já existia (skip idempotente).
- 1: falha de configuração ou estado inconsistente.
"""

import asyncio
import sys

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.database import async_session_factory
from app.core.security.password import hash_password
from app.models.user import User


async def bootstrap() -> int:
    """Cria o admin inicial se ainda não existir. Retorna o exit code."""
    # 1. Verificar configuração
    if not settings.admin_email or not settings.admin_password:
        print(
            "[ERROR] ADMIN_EMAIL and ADMIN_PASSWORD must be set",
            file=sys.stderr,
        )
        return 1

    # 2. Abrir sessão, procurar usuário com o email alvo
    async with async_session_factory() as session:
        result = await session.execute(
            select(User).where(User.email == settings.admin_email)
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            if existing.role == "admin":
                print(f"[SKIP] Admin user already exists: {settings.admin_email}")
                return 0
            print(
                f"[ERROR] User with email {settings.admin_email} exists with "
                f"role '{existing.role}', not 'admin'",
                file=sys.stderr,
            )
            return 1

        # 3. Criar admin
        try:
            user = User(
                email=settings.admin_email,
                password_hash=hash_password(settings.admin_password),
                name="Admin",
                role="admin",
                is_active=True,
            )
            session.add(user)
            await session.commit()
            print(f"[OK] Admin user created: {settings.admin_email}")
            return 0
        except IntegrityError:
            await session.rollback()
            print(
                f"[SKIP] Admin user already exists (race condition): "
                f"{settings.admin_email}"
            )
            return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(bootstrap()))
