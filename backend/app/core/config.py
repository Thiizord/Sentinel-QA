"""Configuração tipada da aplicação, carregada de variáveis de ambiente.

A instância `settings` é criada no nível do módulo para que qualquer erro de
configuração (chave ausente, segredo curto, algoritmo JWT inválido, custo de
bcrypt insuficiente) interrompa a inicialização imediatamente, antes de a API
começar a atender requisições.

Esta tarefa (IAM-00) implementa apenas a fundação: nenhuma autenticação, JWT,
bcrypt, RBAC, CORS, auditoria ou modelo de usuário é criado aqui.
"""

from typing import Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Valores de segredos conhecidamente inválidos, recusados quando
# APP_ENV=production. Impedem que um placeholder de desenvolvimento seja
# promovido inadvertidamente para produção.
DEV_SECRET_KEY_PLACEHOLDERS = frozenset(
    {
        "dev-only-jwt-secret-key-not-valid-in-production",
        "changeme",
        "secret",
        "insecure",
        "dev-only",
    }
)


class Settings(BaseSettings):
    """Configuração da aplicação Sentinel QA."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Segurança (valores de runtime; sem consumer ainda nesta fase) ---
    secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "sentinel-qa"
    jwt_audience: str = "sentinel-qa-api"
    bcrypt_rounds: int = 12
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    rate_limit_login: str = "100/minute"
    api_internal_key: str = ""

    # --- Aplicação ---
    app_env: str = "development"
    cors_origins: str = ""
    auth_allow_registration: bool = False

    # --- Bootstrap do primeiro admin (usadas apenas pelo script bootstrap_admin) ---
    admin_email: str = ""
    admin_password: str = ""

    # --- Persistência ---
    database_url: str

    # --- Evidências ---
    evidence_storage_path: str = "./evidence"
    evidence_retention_days: int = 30

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        """Aceita exclusivamente HS256 nesta fase."""
        if value != "HS256":
            raise ValueError(
                f"jwt_algorithm inválido: {value!r}. Apenas 'HS256' é suportado."
            )
        return value

    @field_validator("bcrypt_rounds")
    @classmethod
    def validate_bcrypt_rounds(cls, value: int) -> int:
        """Exige custo de bcrypt mínimo de 12."""
        if value < 12:
            raise ValueError(f"bcrypt_rounds inválido: {value}. Mínimo exigido: 12.")
        return value

    @model_validator(mode="after")
    def validate_production_secret_key(self) -> Self:
        """Valida segredos e parâmetros de bootstrap.

        Recusa segredos de desenvolvimento quando APP_ENV=production e valida
        o par ADMIN_EMAIL/ADMIN_PASSWORD usado pelo script de bootstrap do
        primeiro admin.
        """
        if self.app_env == "production":
            if self.secret_key in DEV_SECRET_KEY_PLACEHOLDERS:
                raise ValueError(
                    "secret_key é um placeholder de desenvolvimento e não pode ser "
                    "usado com APP_ENV=production. Gere uma chave aleatória de alta "
                    "entropia."
                )

        has_email = bool(self.admin_email)
        has_password = bool(self.admin_password)

        # (a) As duas variáveis devem ser preenchidas em conjunto.
        if has_email != has_password:
            raise ValueError("ADMIN_EMAIL and ADMIN_PASSWORD must be set together")

        # (b) Com ambas preenchidas, validar formato e placeholders.
        if has_email and has_password:
            if "@" not in self.admin_email:
                raise ValueError("ADMIN_EMAIL is not a valid email")
            if self.app_env == "production" and (
                self.admin_email.startswith("dev-only")
                or self.admin_password.startswith("dev-only")
            ):
                raise ValueError(
                    "ADMIN_EMAIL/ADMIN_PASSWORD use placeholder values; "
                    "set real values for production"
                )

        # (c) Ambas vazias: bootstrap é opcional, sem erro.
        return self


# O type: ignore[call-arg] é necessário porque o mypy não enxerga que os campos
# obrigatórios são preenchidos por BaseSettings a partir das variáveis de
# ambiente / arquivo .env no momento da instanciação.
settings = Settings()  # type: ignore[call-arg]
