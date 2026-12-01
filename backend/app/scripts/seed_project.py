"""Seed mínimo: cria 1 projeto admin + membership do admin. Idempotente.

Este script faz parte do esqueleto técnico de TASK-011 (Fase 3), antecipado
para a Fase 2 como pré-requisito do IAM-08 (`require_project_access`).

Cria um único projeto ("Demo Project") cujo owner é o primeiro usuário admin
existente, com o admin também registrado como membro com papel `manager`.

Idempotente: se o projeto já existir (pelo nome), não duplica.

Uso (manualmente, dentro do container do backend):

    python -m app.scripts.seed_project

O script não imprime senha nem hash.

Exit codes:
- 0: projeto criado ou já existia (skip idempotente).
- 1: não há usuário admin (rode bootstrap_admin antes).
"""

import asyncio
import sys

from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.membership import ProjectMember
from app.models.project import Project
from app.models.user import User

SEED_PROJECT_NAME = "Demo Project"


async def seed() -> int:
    """Cria o projeto de demonstração se ainda não existir. Retorna o exit code."""
    async with async_session_factory() as session:
        # 1. Buscar admin
        result = await session.execute(
            select(User).where(User.role == "admin").limit(1)
        )
        admin = result.scalar_one_or_none()
        if admin is None:
            print(
                "[ERROR] No admin user found. Run bootstrap_admin first.",
                file=sys.stderr,
            )
            return 1

        # 2. Verificar se o projeto já existe
        result = await session.execute(
            select(Project).where(Project.name == SEED_PROJECT_NAME)
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            print(
                f"[SKIP] Project already exists: {SEED_PROJECT_NAME} (id={existing.id})"
            )
            return 0

        # 3. Criar projeto
        project = Project(name=SEED_PROJECT_NAME, owner_id=admin.id)
        session.add(project)
        await session.flush()

        # 4. Adicionar membership do admin como manager
        membership = ProjectMember(
            project_id=project.id,
            user_id=admin.id,
            role="manager",
        )
        session.add(membership)
        await session.commit()
        print(
            f"[OK] Project created: {SEED_PROJECT_NAME} "
            f"(id={project.id}, owner={admin.email})"
        )
        return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(seed()))
