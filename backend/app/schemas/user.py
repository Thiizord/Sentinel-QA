"""Schemas de usuário expostos pela API.

O schema de resposta nunca inclui `password_hash` nem `token_version`.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserResponse(BaseModel):
    """Dados públicos de um usuário."""

    id: UUID
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserCreateRequest(BaseModel):
    """Payload de POST /users (criação por admin)."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    name: str = Field(..., min_length=1, max_length=255)
    role: str = Field("viewer", pattern="^(admin|manager|viewer)$")

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        """Recusa senha composta apenas por espaços em branco."""
        if not value.strip():
            raise ValueError("password cannot be blank")
        return value


class UserUpdateRequest(BaseModel):
    """Payload de PATCH /users/{user_id} (atualização por admin).

    Não aceita `password` nem `password_hash`: a troca de senha é uma
    operação separada e exclusiva, jamais um campo de atualização em massa.
    Não aceita `is_active`: a desativação é feita por DELETE /users/{user_id}.
    """

    email: EmailStr | None = None
    name: str | None = Field(None, min_length=1, max_length=255)
    role: str | None = Field(None, pattern="^(admin|manager|viewer)$")
