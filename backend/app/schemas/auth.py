"""Schemas do fluxo de autenticação.

Esta tarefa cobre apenas o registro. Login, refresh e logout pertencem à
IAM-05 e não são implementados aqui.
"""

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """Payload de POST /auth/register."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    name: str = Field(..., min_length=1, max_length=255)

    @field_validator("password")
    @classmethod
    def validate_password_not_blank(cls, value: str) -> str:
        """Recusa senha composta apenas por espaços em branco."""
        if not value.strip():
            raise ValueError("password must not be blank")
        return value
