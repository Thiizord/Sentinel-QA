"""Testes do escopo de acesso por projeto (IAM-08).

Regras verificadas:
- Admin global tem bypass em qualquer projeto.
- Manager/viewer so acessam projetos onde sao membros.
- Projeto inexistente e projeto sem acesso devolvem o MESMO 404, para nao
  revelar a existencia do recurso (anti-enumeracao).
"""

import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import add_member, auth_header, create_project, create_user

# Os testes async usam o modo "auto" do pytest-asyncio, configurado em
# pyproject.toml. Nao se aplica o marcador `anyio`: ele conflita com o
# pytest-asyncio e provoca "asyncio.run() cannot be called from a running
# event loop".


async def test_admin_bypasses_membership(
    client: AsyncClient, admin_token: str, admin_user: Any, db_session: AsyncSession
) -> None:
    """Admin acessa um projeto do qual nao e membro."""
    project = await create_project(db_session, owner_id=admin_user.id)

    response = await client.get(
        f"/projects/{project.id}",
        headers=auth_header(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(project.id)


async def test_member_can_access_project(
    client: AsyncClient, viewer_token: str, viewer_user: Any, db_session: AsyncSession
) -> None:
    """Um membro do projeto acessa o detalhe do projeto."""
    project = await create_project(db_session, owner_id=viewer_user.id)
    await add_member(
        db_session,
        project_id=project.id,
        user_id=viewer_user.id,
        role="viewer",
    )

    response = await client.get(
        f"/projects/{project.id}",
        headers=auth_header(viewer_token),
    )

    assert response.status_code == 200


async def test_non_member_gets_404(
    client: AsyncClient, viewer_token: str, viewer_user: Any, db_session: AsyncSession
) -> None:
    """Quem nao e membro recebe 404 (nao 403), por anti-enumeracao."""
    owner = await create_user(db_session, email="dono@sentinel.example")
    project = await create_project(db_session, owner_id=owner.id)

    response = await client.get(
        f"/projects/{project.id}",
        headers=auth_header(viewer_token),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found"


async def test_unknown_project_and_forbidden_project_are_indistinguishable(
    client: AsyncClient, viewer_token: str, viewer_user: Any, db_session: AsyncSession
) -> None:
    """Projeto inexistente e projeto sem acesso devolvem a MESMA resposta."""
    owner = await create_user(db_session, email="dono2@sentinel.example")
    forbidden = await create_project(db_session, owner_id=owner.id)

    unknown_response = await client.get(
        f"/projects/{uuid.uuid4()}",
        headers=auth_header(viewer_token),
    )
    forbidden_response = await client.get(
        f"/projects/{forbidden.id}",
        headers=auth_header(viewer_token),
    )

    assert unknown_response.status_code == 404
    assert forbidden_response.status_code == 404
    assert unknown_response.json() == forbidden_response.json()


async def test_admin_lists_all_projects(
    client: AsyncClient, admin_token: str, admin_user: Any, db_session: AsyncSession
) -> None:
    """Admin ve todos os projetos na listagem."""
    viewer = await create_user(db_session, email="membro@sentinel.example")
    project = await create_project(db_session, owner_id=viewer.id)

    response = await client.get("/projects", headers=auth_header(admin_token))

    assert response.status_code == 200
    ids = {item["id"] for item in response.json()}
    assert str(project.id) in ids


async def test_member_lists_only_own_projects(
    client: AsyncClient, viewer_token: str, viewer_user: Any, db_session: AsyncSession
) -> None:
    """Um membro ve apenas os projetos onde participa."""
    own = await create_project(db_session, name="Meu Projeto", owner_id=viewer_user.id)
    await add_member(
        db_session,
        project_id=own.id,
        user_id=viewer_user.id,
        role="viewer",
    )

    other_owner = await create_user(db_session, email="outro@sentinel.example")
    await create_project(db_session, name="Projeto Alheio", owner_id=other_owner.id)

    response = await client.get("/projects", headers=auth_header(viewer_token))

    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert "Meu Projeto" in names
    assert "Projeto Alheio" not in names


async def test_non_member_lists_nothing(
    client: AsyncClient, viewer_token: str, viewer_user: Any, db_session: AsyncSession
) -> None:
    """Quem nao participa de nenhum projeto ve uma lista vazia."""
    other_owner = await create_user(db_session, email="semrel@sentinel.example")
    await create_project(db_session, owner_id=other_owner.id)

    response = await client.get("/projects", headers=auth_header(viewer_token))

    assert response.status_code == 200
    assert response.json() == []


async def test_list_projects_requires_authentication(client: AsyncClient) -> None:
    """A listagem exige autenticacao."""
    response = await client.get("/projects")

    assert response.status_code == 401


async def test_admin_bypass_is_audited(
    client: AsyncClient, admin_token: str, admin_user: Any, db_session: AsyncSession
) -> None:
    """O bypass de admin gera o evento `access.bypass`."""
    from sqlalchemy import select

    from app.models.audit import AuditLog

    other = await create_user(db_session, email="dono3@sentinel.example")
    project = await create_project(db_session, owner_id=other.id)

    response = await client.get(
        f"/projects/{project.id}",
        headers=auth_header(admin_token),
    )
    assert response.status_code == 200

    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "access.bypass")
    )
    rows = list(result.scalars().all())
    assert len(rows) >= 1
    assert rows[0].actor_user_id == admin_user.id


async def test_access_denied_is_audited_for_non_member(
    client: AsyncClient, viewer_token: str, viewer_user: Any, db_session: AsyncSession
) -> None:
    """A negacao por falta de membership gera o evento `access.denied`."""
    from sqlalchemy import select

    from app.models.audit import AuditLog

    owner = await create_user(db_session, email="dono4@sentinel.example")
    project = await create_project(db_session, owner_id=owner.id)

    response = await client.get(
        f"/projects/{project.id}",
        headers=auth_header(viewer_token),
    )
    assert response.status_code == 404

    result = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "access.denied")
    )
    rows = list(result.scalars().all())
    assert len(rows) >= 1
    assert rows[0].result == "denied"
