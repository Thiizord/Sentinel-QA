"""Rotas administrativas (v1).

Esta tarefa implementa apenas a consulta do log de auditoria, restrita a
admin via a permissão global `audit:read` (IAM-07).

O log é append-only: não há endpoints para criar, alterar ou remover
registros.
"""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas.audit import AuditLogResponse

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/audit", response_model=list[AuditLogResponse])
async def list_audit_log(
    action: str | None = Query(None, description="Filtrar por action exata"),
    actor_user_id: UUID | None = Query(None, description="Filtrar por actor_user_id"),
    from_date: datetime | None = Query(None, description="Início do intervalo"),
    to_date: datetime | None = Query(None, description="Fim do intervalo"),
    limit: int = Query(100, ge=1, le=1000, description="Máximo de registros"),
    offset: int = Query(0, ge=0, description="Deslocamento da paginação"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permission("audit:read")),
):
    """Lista os registros de auditoria, do mais recente para o mais antigo.

    Requer a permissão global `audit:read`, que no RBAC global pertence
    apenas ao papel admin.
    """
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    if actor_user_id is not None:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    if from_date is not None:
        stmt = stmt.where(AuditLog.created_at >= from_date)
    if to_date is not None:
        stmt = stmt.where(AuditLog.created_at <= to_date)

    result = await db.execute(stmt)
    return list(result.scalars().all())
