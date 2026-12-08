"""Service de auditoria append-only.

Escreve eventos sensíveis em `audit_log`. A gravação é best-effort: nunca
levanta exceção, para que uma falha de auditoria não derrube a requisição de
negócio que originou o evento.

A escrita usa uma sessão separada (`async_session_factory`), para não
interferir na transação de negócio em andamento.

Nenhum token, senha ou hash deve ser passado em `detail`.
"""

import sys
from typing import Any
from uuid import UUID

from app.core.database import async_session_factory
from app.models.audit import AuditLog
from app.models.user import User


async def log_event(
    action: str,
    result: str,
    *,
    actor_user: User | None = None,
    actor_user_id: UUID | None = None,
    actor_role: str | None = None,
    resource_type: str | None = None,
    resource_id: UUID | None = None,
    project_id: UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """Registra um evento de auditoria. Nunca levanta exceção.

    Args:
        action: identificador do evento (ex: `auth.login.success`).
        result: desfecho do evento (ex: `allowed`, `denied`).
        actor_user: usuário ator, quando conhecido.
        actor_user_id: id do ator, quando o usuário não está disponível.
        actor_role: papel do ator, quando conhecido.
        resource_type: tipo do recurso afetado (ex: `project`).
        resource_id: id do recurso afetado.
        project_id: id do projeto relacionado.
        ip_address: IP de origem.
        user_agent: User-Agent do cliente.
        detail: detalhes estruturados do evento, sem dados sensíveis.
    """
    try:
        user_id = actor_user.id if actor_user is not None else actor_user_id
        role = actor_role or (actor_user.role if actor_user is not None else None)

        entry = AuditLog(
            actor_user_id=user_id,
            actor_role=role,
            action=action,
            result=result,
            resource_type=resource_type,
            resource_id=resource_id,
            project_id=project_id,
            ip_address=ip_address,
            user_agent=user_agent,
            detail=detail,
        )

        async with async_session_factory() as session:
            session.add(entry)
            await session.commit()
    except Exception as exc:
        # Auditoria é best-effort: a falha é reportada, mas nunca propagada.
        print(f"[audit] failed to write event {action}: {exc}", file=sys.stderr)
