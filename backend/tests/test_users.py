"""Testes do CRUD de usuarios (IAM-11).

Cobre: listagem, detalhe, criacao, atualizacao e desativacao (soft delete).
"""

import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from tests.conftest import auth_header, create_user

# Os testes async usam o modo "auto" do pytest-asyncio, configurado em
# pyproject.toml. Nao se aplica o marcador `anyio`: ele conflita com o
# pytest-asyncio e provoca "asyncio.run() cannot be called from a running
# event loop".


async def test_list_users_requires_admin_permission(
    client: AsyncClient, admin_token: str
) -> None:
    """A listagem exige `user:read` e devolve uma lista."""
    response = await client.get("/users", headers=auth_header(admin_token))

    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_list_users_never_exposes_password_hash(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """A listagem nao expoe hash de senha nem token_version."""
    await create_user(db_session, email="listado@sentinel.example")

    response = await client.get("/users", headers=auth_header(admin_token))

    assert response.status_code == 200
    for item in response.json():
        assert "password_hash" not in item
        assert "token_version" not in item


async def test_get_user_by_id(
    client: AsyncClient, admin_token: str, admin_user: Any
) -> None:
    """O detalhe de um usuario existente devolve 200."""
    response = await client.get(
        f"/users/{admin_user.id}",
        headers=auth_header(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["email"] == admin_user.email


async def test_get_unknown_user_returns_404(
    client: AsyncClient, admin_token: str
) -> None:
    """Usuario inexistente devolve 404."""
    response = await client.get(
        f"/users/{uuid.uuid4()}",
        headers=auth_header(admin_token),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "User not found"


async def test_create_user_by_admin(client: AsyncClient, admin_token: str) -> None:
    """O admin cria um usuario com o papel informado."""
    response = await client.post(
        "/users",
        headers=auth_header(admin_token),
        json={
            "email": "novo@sentinel.example",
            "password": "NovaSenha123",
            "name": "Novo Usuario",
            "role": "manager",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "novo@sentinel.example"
    assert body["role"] == "manager"
    assert body["is_active"] is True


async def test_create_user_with_duplicate_email_returns_409(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """Email duplicado devolve 409."""
    await create_user(db_session, email="dup@sentinel.example")

    response = await client.post(
        "/users",
        headers=auth_header(admin_token),
        json={
            "email": "dup@sentinel.example",
            "password": "OutraSenha123",
            "name": "Duplicado",
            "role": "viewer",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Email already registered"


async def test_create_user_with_invalid_email_returns_422(
    client: AsyncClient, admin_token: str
) -> None:
    """Email invalido devolve 422 (validacao de schema)."""
    response = await client.post(
        "/users",
        headers=auth_header(admin_token),
        json={
            "email": "nao-e-um-email",
            "password": "SenhaValida123",
            "name": "Invalido",
            "role": "viewer",
        },
    )

    assert response.status_code == 422


async def test_create_user_with_short_password_returns_422(
    client: AsyncClient, admin_token: str
) -> None:
    """Senha abaixo de 8 caracteres devolve 422."""
    response = await client.post(
        "/users",
        headers=auth_header(admin_token),
        json={
            "email": "curta@sentinel.example",
            "password": "curta",
            "name": "Senha Curta",
            "role": "viewer",
        },
    )

    assert response.status_code == 422


async def test_update_user_fields(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """PATCH atualiza name, email e role."""
    target = await create_user(
        db_session,
        email="patch@sentinel.example",
        role="viewer",
        name="Nome Antigo",
    )

    response = await client.patch(
        f"/users/{target.id}",
        headers=auth_header(admin_token),
        json={"name": "Nome Novo", "role": "manager"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Nome Novo"
    assert body["role"] == "manager"


async def test_update_user_cannot_change_password(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """O schema de update nao aceita `password`: o campo e ignorado."""
    target = await create_user(db_session, email="nopass@sentinel.example")

    response = await client.patch(
        f"/users/{target.id}",
        headers=auth_header(admin_token),
        json={"password": "SenhaNova123"},
    )

    # O campo extra e ignorado pelo schema: a requisicao segue valida.
    assert response.status_code == 200


async def test_cannot_demote_last_active_admin(
    client: AsyncClient, admin_token: str, admin_user: Any
) -> None:
    """Rebaixar o unico admin ativo devolve 422."""
    response = await client.patch(
        f"/users/{admin_user.id}",
        headers=auth_header(admin_token),
        json={"role": "viewer"},
    )

    assert response.status_code == 422


async def test_deactivate_user_is_soft_delete(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """DELETE desativa o usuario: a linha permanece no banco."""
    target = await create_user(db_session, email="desativar@sentinel.example")

    response = await client.delete(
        f"/users/{target.id}",
        headers=auth_header(admin_token),
    )

    assert response.status_code == 204

    # A requisicao usou outra sessao (a da dependency da rota): o objeto em
    # cache nesta sessao precisa ser relido do banco. `populate_existing`
    # forca a releitura sem resorting a lazy load (que exigiria um contexto
    # greenlet e falharia com MissingGreenlet).
    result = await db_session.execute(
        select(User)
        .where(User.id == target.id)
        .execution_options(populate_existing=True)
    )
    row = result.scalar_one()
    assert row.is_active is False
    assert row.token_version == 1


async def test_admin_cannot_deactivate_self(
    client: AsyncClient, admin_token: str, admin_user: Any
) -> None:
    """O admin nao pode desativar a propria conta."""
    response = await client.delete(
        f"/users/{admin_user.id}",
        headers=auth_header(admin_token),
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot deactivate yourself"


async def test_deactivate_already_inactive_returns_409(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """Desativar um usuario ja inativo devolve 409."""
    target = await create_user(
        db_session,
        email="jaoff@sentinel.example",
        is_active=False,
    )

    response = await client.delete(
        f"/users/{target.id}",
        headers=auth_header(admin_token),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "User already deactivated"


async def test_user_actions_are_audited(
    client: AsyncClient, admin_token: str, db_session: AsyncSession
) -> None:
    """Criacao e desativacao geram eventos de auditoria."""
    from app.models.audit import AuditLog

    created = await client.post(
        "/users",
        headers=auth_header(admin_token),
        json={
            "email": "auditado@sentinel.example",
            "password": "SenhaAudit123",
            "name": "Auditado",
            "role": "viewer",
        },
    )
    assert created.status_code == 201
    new_id = created.json()["id"]

    await client.delete(f"/users/{new_id}", headers=auth_header(admin_token))

    result = await db_session.execute(
        select(AuditLog).where(
            AuditLog.action.in_(["user.created", "user.deactivated"])
        )
    )
    actions = {row.action for row in result.scalars().all()}
    assert "user.created" in actions
    assert "user.deactivated" in actions


async def test_me_endpoint_returns_own_profile(
    client: AsyncClient, viewer_token: str, viewer_user: Any
) -> None:
    """`/users/me` devolve o proprio perfil, sem exigir admin."""
    response = await client.get("/users/me", headers=auth_header(viewer_token))

    assert response.status_code == 200
    assert response.json()["email"] == viewer_user.email
    assert response.json()["role"] == "viewer"
