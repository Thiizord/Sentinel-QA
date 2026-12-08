"""Modelos de domínio do Sentinel QA.

A importação dos modelos garante o registro das tabelas em `Base.metadata`,
necessário para a introspecção de schema pelo Alembic (autogenerate).
"""

from app.models.audit import AuditLog
from app.models.membership import ProjectMember
from app.models.project import Project
from app.models.session import RefreshToken
from app.models.user import User

__all__ = ["User", "RefreshToken", "Project", "ProjectMember", "AuditLog"]
