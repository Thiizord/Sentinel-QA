"""Schemas de usuário expostos pela API.

O schema de resposta nunca inclui `password_hash` nem `token_version`.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    """Dados públicos de um usuário."""

    id: UUID
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
