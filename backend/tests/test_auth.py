"""Testes do fluxo de autenticacao (IAM-04 a IAM-06).

Cobre: registro publico (opt-in), login, validacao do access token,
rotacao do refresh token, deteccao de reuso e logout.
"""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import RefreshToken
from tests.conftest import DEFAULT_PASSWORD, auth_header, create_user, login

# Os testes async usam o modo "auto" do pytest-asyncio, configurado em
# pyproject.toml. Nao se aplica o marcador `anyio`: ele conflita com o
# pytest-asyncio e provoca "asyncio.run() cannot be called from a running
# event loop".


async def test_register_disabled_by_default(client: AsyncClient) -> None:
    """Com AUTH_ALLOW_REGISTRATION=false o registro devolve 403."""
    response = await client.post(
        "/auth/register",
        json={
            "email": "novo@sentinel.example",
            "password": "RegisterPass123",
            "name": "Novo Usuario",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Registration is disabled"


async def test_login_success_returns_token_pair(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Login valido devolve access token, refresh token e expiracao."""
    await create_user(db_session, email="login@sentinel.example", role="viewer")

    response = await client.post(
        "/auth/login",
        json={"email": "login@sentinel.example", "password": DEFAULT_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert len(body["access_token"]) > 0
    assert len(body["refresh_token"]) > 0


async def test_login_with_invalid_password(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Senha incorreta devolve 401 com mensagem generica."""
    await create_user(db_session, email="wrongpass@sentinel.example")

    response = await client.post(
        "/auth/login",
        json={"email": "wrongpass@sentinel.example", "password": "SenhaErrada123"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"


async def test_login_with_unknown_email_returns_same_message(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Email inexistente devolve a MESMA mensagem de senha incorreta.

    A resposta nao pode revelar se a conta existe.
    """
    await create_user(db_session, email="existe@sentinel.example")

    unknown = await client.post(
        "/auth/login",
        json={"email": "naoexiste@sentinel.example", "password": "Qualquer123"},
    )
    wrong_password = await client.post(
        "/auth/login",
        json={"email": "existe@sentinel.example", "password": "Qualquer123"},
    )

    assert unknown.status_code == 401
    assert wrong_password.status_code == 401
    assert unknown.json() == wrong_password.json()


async def test_login_of_inactive_user_is_blocked(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Usuario desativado nao consegue fazer login (403) nem recebe token."""
    await create_user(
        db_session,
        email="inativo@sentinel.example",
        is_active=False,
    )

    response = await client.post(
        "/auth/login",
        json={"email": "inativo@sentinel.example", "password": DEFAULT_PASSWORD},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Account disabled"


async def test_login_persists_refresh_token_hash(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """O refresh token e armazenado apenas como hash SHA-256, em claro nunca."""
    user = await create_user(db_session, email="hash@sentinel.example")

    tokens = await login(client, email=user.email)

    result = await db_session.execute(select(RefreshToken))
    rows = list(result.scalars().all())

    assert len(rows) == 1
    stored = rows[0].token_hash
    assert stored != tokens["refresh_token"]
    assert len(stored) == 64  # SHA-256 em hex


async def test_me_requires_token(client: AsyncClient) -> None:
    """GET /auth/me sem token devolve 401 com WWW-Authenticate."""
    response = await client.get("/auth/me")

    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"


async def test_me_with_invalid_token(client: AsyncClient) -> None:
    """GET /auth/me com token invalido devolve 401."""
    response = await client.get(
        "/auth/me",
        headers=auth_header("token.invalido.aqui"),
    )

    assert response.status_code == 401


async def test_me_returns_current_user(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """GET /auth/me devolve o perfil do usuario autenticado, sem hash."""
    user = await create_user(
        db_session,
        email="me@sentinel.example",
        role="manager",
        name="Manager Teste",
    )

    tokens = await login(client, email=user.email)
    response = await client.get(
        "/auth/me",
        headers=auth_header(tokens["access_token"]),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == user.email
    assert body["role"] == "manager"
    assert body["name"] == "Manager Teste"
    # Nunca expor segredos.
    assert "password_hash" not in body
    assert "token_version" not in body


async def test_me_with_refresh_token_as_access_token(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Um refresh token nao serve como access token."""
    user = await create_user(db_session, email="wrongtype@sentinel.example")

    tokens = await login(client, email=user.email)
    response = await client.get(
        "/auth/me",
        headers=auth_header(tokens["refresh_token"]),
    )

    assert response.status_code == 401


async def test_refresh_rotates_the_token(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """O refresh emite um par novo e invalida o token anterior."""
    user = await create_user(db_session, email="rotate@sentinel.example")
    tokens = await login(client, email=user.email)

    response = await client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert response.status_code == 200
    rotated = response.json()
    assert rotated["refresh_token"] != tokens["refresh_token"]
    assert len(rotated["access_token"]) > 0

    # O token antigo fica revogado e aponta para o novo.
    result = await db_session.execute(select(RefreshToken))
    rows = {row.token_hash: row for row in result.scalars().all()}
    old = next(row for row in rows.values() if row.replaced_by_id is not None)
    assert old.revoked_at is not None


async def test_refresh_with_unknown_token(client: AsyncClient) -> None:
    """Refresh com token desconhecido devolve 401."""
    response = await client.post(
        "/auth/refresh",
        json={"refresh_token": "token-que-nunca-existiu"},
    )

    assert response.status_code == 401


async def test_reusing_a_rotated_refresh_token_revokes_the_family(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Reusar um token ja rotacionado revoga toda a familia da sessao."""
    user = await create_user(db_session, email="reuse@sentinel.example")
    tokens = await login(client, email=user.email)

    # Primeira rotacao: emite o token novo.
    first = await client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert first.status_code == 200
    new_refresh = first.json()["refresh_token"]

    # Reuso do token antigo: deve falhar e revogar a familia.
    reuse = await client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse.status_code == 401

    # O token novo, da mesma familia, tambem foi revogado.
    after = await client.post(
        "/auth/refresh",
        json={"refresh_token": new_refresh},
    )
    assert after.status_code == 401


async def test_logout_revokes_the_family(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Logout revoga a familia; o refresh deixa de funcionar."""
    user = await create_user(db_session, email="logout@sentinel.example")
    tokens = await login(client, email=user.email)

    response = await client.post(
        "/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 204

    refresh = await client.post(
        "/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh.status_code == 401


async def test_logout_is_idempotent(client: AsyncClient) -> None:
    """Logout com token inexistente ainda devolve 204."""
    response = await client.post(
        "/auth/logout",
        json={"refresh_token": "token-inexistente"},
    )

    assert response.status_code == 204


async def test_deactivated_user_token_is_revoked(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Desativar o usuario invalida os access tokens ja emitidos."""
    user = await create_user(db_session, email="revoked@sentinel.example")
    tokens = await login(client, email=user.email)

    # Antes da desativacao, o token funciona.
    ok = await client.get(
        "/auth/me",
        headers=auth_header(tokens["access_token"]),
    )
    assert ok.status_code == 200

    user.is_active = False
    user.token_version += 1
    await db_session.commit()

    # Depois, o mesmo token e rejeitado.
    revoked = await client.get(
        "/auth/me",
        headers=auth_header(tokens["access_token"]),
    )
    assert revoked.status_code == 401


async def test_login_stores_user_agent_and_ip(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """O login registra o user-agent e o IP de origem na sessao."""
    user = await create_user(db_session, email="meta@sentinel.example")

    response = await client.post(
        "/auth/login",
        json={"email": user.email, "password": DEFAULT_PASSWORD},
        headers={"User-Agent": "pytest-agent/1.0"},
    )
    assert response.status_code == 200

    result = await db_session.execute(select(RefreshToken))
    row = result.scalar_one()
    assert row.user_agent == "pytest-agent/1.0"
    assert row.ip_address is not None
