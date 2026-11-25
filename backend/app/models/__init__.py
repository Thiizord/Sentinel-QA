"""Modelos de domínio do Sentinel QA.

A importação dos modelos garante o registro das tabelas em `Base.metadata`,
necessário para a introspecção de schema pelo Alembic (autogenerate).
"""

from app.models.session import RefreshToken
from app.models.user import User

__all__ = ["User", "RefreshToken"]
