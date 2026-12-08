"""Testes do endpoint de health check."""

from httpx import AsyncClient


async def test_health_returns_ok(client: AsyncClient) -> None:
    """GET /health responde 200 com o status ok."""
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_does_not_require_authentication(client: AsyncClient) -> None:
    """GET /health é público: nao exige token."""
    response = await client.get("/health")

    assert response.status_code == 200
    assert "WWW-Authenticate" not in response.headers
