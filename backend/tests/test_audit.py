"""Testes do log de auditoria append-only (IAM-10).

Verifica tanto o comportamento da API de consulta quanto a imutabilidade
garantida pelos triggers do banco (`BEFORE UPDATE` / `BEFORE DELETE`).
"""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.services.audit import log_event
from tests.conftest import auth_header, login

# Os testes async usam o modo "auto" do pytest-asyncio, configurado em
# pyproject.toml. Nao se aplica o marcador `anyio`: ele conflita com o
# pytest-asyncio e provoca "asyncio.run() cannot be called from a running
# event loop".


async def test_admin_can_list_audit_log(client: AsyncClient, admin_token: str) -> None:
    """A listagem do log exige `audit:read` e devolve uma lista."""
    response = await client.get("/admin/audit", headers=auth_header(admin_token))

    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_viewer_cannot_list_audit_log(
    client: AsyncClient, viewer_token: str
) -> None:
    """Viewer nao possui `audit:read`."""
    response = await client.get("/admin/audit", headers=auth_header(viewer_token))

    assert response.status_code == 403


async def test_audit_log_requires_authentication(client: AsyncClient) -> None:
    """Sem token, a rota devolve 401."""
    response = await client.get("/admin/audit")

    assert response.status_code == 401


async def test_login_success_is_audited(
    client: AsyncClient, db_session: AsyncSession, admin_user: Any
) -> None:
    """Um login bem-sucedido gera `auth.login.success`."""
    await login(client, email=admin_user.email)

    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "auth.login.success")
    )
    rows = list(result.scalars().all())
    assert len(rows) >= 1
    assert rows[0].result == "allowed"


async def test_login_failure_is_audited(
    client: AsyncClient, db_session: AsyncSession, admin_user: Any
) -> None:
    """Uma senha incorreta gera `auth.login.failed` com resultado denied."""
    await client.post(
        "/auth/login",
        json={"email": admin_user.email, "password": "SenhaErrada123"},
    )

    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "auth.login.failed")
    )
    rows = list(result.scalars().all())
    assert len(rows) >= 1
    assert rows[0].result == "denied"


async def test_audit_log_filter_by_action(
    client: AsyncClient, db_session: AsyncSession, admin_user: Any
) -> None:
    """O filtro por `action` restringe o resultado."""
    await login(client, email=admin_user.email)
    await client.post(
        "/auth/login",
        json={"email": admin_user.email, "password": "SenhaErrada123"},
    )

    response = await client.get(
        "/admin/audit",
        headers=auth_header(
            (await login(client, email=admin_user.email))["access_token"]
        ),
        params={"action": "auth.login.failed"},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body) >= 1
    assert all(item["action"] == "auth.login.failed" for item in body)


async def test_audit_log_limit_and_offset(
    client: AsyncClient, db_session: AsyncSession, admin_user: Any
) -> None:
    """`limit` e `offset` controlam a paginacao."""
    for _ in range(3):
        await login(client, email=admin_user.email)

    tokens = await login(client, email=admin_user.email)
    headers = auth_header(tokens["access_token"])

    limited = await client.get(
        "/admin/audit",
        headers=headers,
        params={"limit": 2},
    )
    assert limited.status_code == 200
    assert len(limited.json()) <= 2

    invalid = await client.get(
        "/admin/audit",
        headers=headers,
        params={"limit": 0},
    )
    assert invalid.status_code == 422


async def test_audit_log_is_returned_newest_first(
    client: AsyncClient, db_session: AsyncSession, admin_user: Any
) -> None:
    """A listagem ordena do mais recente para o mais antigo."""
    await login(client, email=admin_user.email)
    tokens = await login(client, email=admin_user.email)

    response = await client.get(
        "/admin/audit",
        headers=auth_header(tokens["access_token"]),
    )

    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert ids == sorted(ids, reverse=True)


async def test_log_event_never_raises(db_session: AsyncSession) -> None:
    """`log_event` e best-effort: nunca propaga excecao."""
    # Referencia a um usuario inexistente viola a FK: o servico deve absorver.
    await log_event(
        "auth.login.success",
        "allowed",
        actor_user_id=uuid.uuid4(),
    )


async def test_audit_log_cannot_be_updated_by_triggers(
    db_session: AsyncSession, db_engine: Any
) -> None:
    """O trigger `audit_log_no_update` bloqueia UPDATE na tabela."""
    from sqlalchemy import text

    async with db_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO audit_log (action, result) "
                "VALUES ('test.event', 'allowed')"
            )
        )

    with pytest.raises(DBAPIError):
        await db_session.execute(
            text("UPDATE audit_log SET action = 'test.modificado'")
        )
    await db_session.rollback()


async def test_audit_log_cannot_be_deleted_by_triggers(
    db_session: AsyncSession, db_engine: Any
) -> None:
    """O trigger `audit_log_no_delete` bloqueia DELETE na tabela."""
    from sqlalchemy import text

    async with db_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO audit_log (action, result) "
                "VALUES ('test.event2', 'allowed')"
            )
        )

    with pytest.raises(DBAPIError):
        await db_session.execute(text("DELETE FROM audit_log"))
    await db_session.rollback()


async def test_audit_log_truncate_is_allowed(
    db_session: AsyncSession, db_engine: Any
) -> None:
    """TRUNCATE nao dispara os triggers de linha: cleanup de teste funciona.

    Esta e a garantia que permite a fixture de limpeza da suite.
    """
    from sqlalchemy import text

    async with db_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO audit_log (action, result) "
                "VALUES ('test.event3', 'allowed')"
            )
        )

    async with db_engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE audit_log"))

    result = await db_session.execute(select(AuditLog))
    assert list(result.scalars().all()) == []


async def test_audit_log_never_stores_passwords(
    client: AsyncClient, db_session: AsyncSession, admin_user: Any
) -> None:
    """O detalhe do evento de login nao contem a senha em claro."""
    await client.post(
        "/auth/login",
        json={"email": admin_user.email, "password": "SenhaMuitoSecreta123"},
    )

    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "auth.login.failed")
    )
    row = result.scalar_one()
    detail_text = str(row.detail)
    assert "SenhaMuitoSecreta123" not in detail_text
    assert "password" not in detail_text.lower()
