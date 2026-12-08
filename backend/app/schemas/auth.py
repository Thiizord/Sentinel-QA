"""Schemas do fluxo de autenticação.

Cobre o registro público de usuários (IAM-04) e o ciclo de sessão
(IAM-05): login, refresh com rotação e logout.

Nenhum schema deste módulo devolve o `password_hash` do usuário: os dados do
usuário são expostos por GET /users/me (IAM-11), que ainda não existe.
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


class LoginRequest(BaseModel):
    """Payload de POST /auth/login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)


class RefreshRequest(BaseModel):
    """Payload de POST /auth/refresh e POST /auth/logout.

    No MVP (sem frontend) o refresh token viaja no corpo da requisição. A
    migração para cookie httpOnly fica para a FE-02.
    """

    refresh_token: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    """Resposta de POST /auth/login e POST /auth/refresh.

    Não inclui dados do usuário: isso pertence a GET /users/me (IAM-11).
    """

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
