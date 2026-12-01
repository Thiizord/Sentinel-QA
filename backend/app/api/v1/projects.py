"""Rotas de leitura de projetos (v1).

Esta tarefa implementa apenas a listagem e o detalhe de projeto, com controle
de acesso por projeto (`require_project_access`).

CRUD de projetos (POST/PUT/DELETE) e gerenciamento de membros
(POST/DELETE /projects/{id}/members) pertencem à Fase 3 e não são
implementados aqui.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_project_access
from app.core.database import get_db
from app.models.membership import ProjectMember
from app.models.project import Project
from app.models.user import User
from app.schemas.project import ProjectResponse

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Lista os projetos acessíveis pelo usuário autenticado.

    - admin: todos os projetos.
    - manager/viewer: apenas os projetos onde o usuário é membro.
    """
    if current_user.role == "admin":
        result = await db.execute(select(Project).order_by(Project.created_at))
        return list(result.scalars().all())

    result = await db.execute(
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == current_user.id)
        .order_by(Project.created_at)
    )
    return list(result.scalars().all())


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    current_user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
):
    """Detalhe de um projeto.

    `require_project_access` já validou existência e acesso: projeto
    inexistente ou sem acesso resulta em 404, para não revelar a existência
    do recurso (ADR-002, requisito D-B).
    """
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()

    # require_project_access garantiu que o projeto existe; checagem defensiva.
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    return project
