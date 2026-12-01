"""Schemas de auditoria expostos pela API.

O schema de resposta não inclui credenciais: o log de auditoria é append-only
e nunca deve conter tokens, senhas ou hashes.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    """Registro de evento de auditoria."""

    id: int
    actor_user_id: UUID | None
    actor_role: str | None
    action: str
    result: str
    resource_type: str | None
    resource_id: UUID | None
    project_id: UUID | None
    ip_address: str | None
    user_agent: str | None
    detail: dict[str, Any] | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
