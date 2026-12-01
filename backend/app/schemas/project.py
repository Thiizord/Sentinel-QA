"""Schemas de projeto expostos pela API.

O schema de resposta não inclui membros, papel do usuário no projeto nem
contagem de membros: são dados de autorização, não de apresentação do
recurso.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProjectResponse(BaseModel):
    """Dados públicos de um projeto."""

    id: UUID
    name: str
    description: str | None
    owner_id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
