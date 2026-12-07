"""Testes do RBAC global e da separacao entre 401 e 403 (IAM-07).

Regra central: 401 = nao autenticado; 403 = autenticado mas sem permissao.
"""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.permissions import (
    PERMISSIONS,
    ROLE_PERMISSIONS,
    has_permission,
)
from tests.conftest import auth_header, login

# Os testes async usam o modo "auto" do pytest-asyncio, configurado em
# pyproject.toml. Nao se aplica o marcador `anyio`: ele conflita com o
# pytest-asyncio e provoca "asyncio.run() cannot be called from a running
# event loop".


# --------------------------------------------------------------------------
# Catalogo de permissoes
# --------------------------------------------------------------------------


def test_admin_holds_all_permissions() -> None:
    """Admin detem as nove permissoes globais."""
    assert ROLE_PERMISSIONS["admin"] == PERMISSIONS
    assert len(PERMISSIONS) == 9


def test_manager_and_viewer_have_no_global_permissions() -> None:
    """Manager e viewer nao possuem permissoes globais."""
    assert ROLE_PERMISSIONS["manager"] == frozenset()
    assert ROLE_PERMISSIONS["viewer"] == frozenset()


def test_has_permission_returns_false_for_unknown_role() -> None:
    """Um papel desconhecido nao tem nenhuma permissao."""
    assert has_permission("superadmin", "user:read") is False
    assert has_permission("", "user:read") is False


# --------------------------------------------------------------------------
# 401 vs 403
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "/users",
        "/users/me",
        "/projects",
        "/admin/audit",
    ],
)
async def test_protected_routes_require_authentication(
    client: AsyncClient, path: str
) -> None:
    """Sem token, as rotas protegidas devolvem 401 (nunca 403)."""
    response = await client.get(path)

    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"


async def test_admin_can_list_users(client: AsyncClient, admin_token: str) -> None:
    """Admin passa na permissao `user:read`."""
    response = await client.get("/users", headers=auth_header(admin_token))

    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_viewer_cannot_list_users(client: AsyncClient, viewer_token: str) -> None:
    """Viewer autenticado mas sem `user:read` recebe 403."""
    response = await client.get("/users", headers=auth_header(viewer_token))

    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient permissions"


async def test_manager_cannot_list_users(
    client: AsyncClient, manager_token: str
) -> None:
    """Manager autenticado mas sem `user:read` recebe 403."""
    response = await client.get("/users", headers=auth_header(manager_token))

    assert response.status_code == 403


async def test_viewer_cannot_read_audit_log(
    client: AsyncClient, viewer_token: str
) -> None:
    """A leitura do log de auditoria exige `audit:read` (apenas admin)."""
    response = await client.get("/admin/audit", headers=auth_header(viewer_token))

    assert response.status_code == 403


async def test_admin_can_read_audit_log(client: AsyncClient, admin_token: str) -> None:
    """Admin passa na permissao `audit:read`."""
    response = await client.get("/admin/audit", headers=auth_header(admin_token))

    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_viewer_can_read_own_profile(
    client: AsyncClient, viewer_token: str
) -> None:
    """`/users/me` exige apenas autenticacao: qualquer papel passa."""
    response = await client.get("/users/me", headers=auth_header(viewer_token))

    assert response.status_code == 200
    assert response.json()["role"] == "viewer"


@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/users"),
        ("patch", "/users/00000000-0000-0000-0000-000000000000"),
        ("delete", "/users/00000000-0000-0000-0000-000000000000"),
    ],
)
async def test_write_operations_require_admin(
    client: AsyncClient, viewer_token: str, method: str, path: str
) -> None:
    """Operacoes de escrita em /users sao restritas a admin."""
    response = await client.request(
        method,
        path,
        headers=auth_header(viewer_token),
        json={"email": "x@sentinel.example", "password": "Senha12345", "name": "X"},
    )

    assert response.status_code == 403


async def test_access_denied_is_audited(
    client: AsyncClient, db_session: AsyncSession, viewer_user: Any
) -> None:
    """A negacao de acesso gera um evento `access.denied`."""
    from sqlalchemy import select

    from app.models.audit import AuditLog

    response = await client.get(
        "/users",
        headers=auth_header(
            (await login(client, email=viewer_user.email))["access_token"]
        ),
    )
    assert response.status_code == 403

    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "access.denied")
    )
    rows = list(result.scalars().all())
    assert len(rows) >= 1
    assert rows[0].result == "denied"
