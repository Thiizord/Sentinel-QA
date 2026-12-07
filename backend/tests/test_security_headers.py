"""Testes dos security headers e do CORS (IAM-12).

Verifica os cinco headers de seguranca aplicados a TODAS as respostas
(inclusive erros) e o comportamento do middleware de CORS.
"""

import pytest
from httpx import AsyncClient

# Os cinco headers que o SecurityHeadersMiddleware deve aplicar.
EXPECTED_SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "content-security-policy": "default-src 'self'; frame-ancestors 'none'",
    "permissions-policy": "geolocation=(), microphone=(), camera=()",
}


def assert_security_headers(response: object) -> None:
    """Verifica que a resposta carrega os cinco headers de seguranca."""
    headers = response.headers  # type: ignore[attr-defined]
    for name, expected_value in EXPECTED_SECURITY_HEADERS.items():
        assert name in headers, f"header ausente: {name}"
        assert headers[name] == expected_value, (
            f"valor inesperado em {name}: {headers[name]!r} != {expected_value!r}"
        )


async def test_security_headers_on_health(client: AsyncClient) -> None:
    """Uma resposta 200 normal carrega os cinco headers."""
    response = await client.get("/health")

    assert response.status_code == 200
    assert_security_headers(response)


async def test_security_headers_on_error_response(client: AsyncClient) -> None:
    """Uma resposta de erro 404 tambem carrega os headers."""
    response = await client.get("/rota-que-nao-existe")

    assert response.status_code == 404
    assert_security_headers(response)


async def test_security_headers_on_unauthorized_response(client: AsyncClient) -> None:
    """Uma resposta 401 tambem carrega os headers."""
    response = await client.get("/users/me")

    assert response.status_code == 401
    assert_security_headers(response)


async def test_hsts_absent_in_development(client: AsyncClient) -> None:
    """HSTS nao e enviado fora de producao (APP_ENV=development)."""
    response = await client.get("/health")

    assert "strict-transport-security" not in response.headers


async def test_cors_preflight_allows_configured_origin(client: AsyncClient) -> None:
    """O preflight de uma origem configurada recebe os headers de CORS."""
    response = await client.request(
        "OPTIONS",
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == (
        "http://localhost:5173"
    )
    assert response.headers.get("access-control-allow-credentials") == "true"
    # Os security headers tambem cobrem o preflight.
    assert_security_headers(response)


async def test_cors_preflight_rejects_unknown_origin(client: AsyncClient) -> None:
    """Uma origem nao configurada nao recebe `Access-Control-Allow-Origin`."""
    response = await client.request(
        "OPTIONS",
        "/health",
        headers={
            "Origin": "http://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    assert_security_headers(response)


async def test_cors_actual_request_with_allowed_origin(client: AsyncClient) -> None:
    """Uma requisicao real de uma origem permitida recebe o header de CORS."""
    response = await client.get(
        "/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == (
        "http://localhost:5173"
    )


async def test_cors_actual_request_with_unknown_origin(client: AsyncClient) -> None:
    """Uma requisicao real de uma origem desconhecida nao recebe o header."""
    response = await client.get(
        "/health",
        headers={"Origin": "http://evil.example.com"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    "path",
    [
        "/health",
        "/auth/me",
        "/users",
        "/projects",
        "/admin/audit",
        "/rota-inexistente",
    ],
)
async def test_security_headers_present_on_all_routes(
    client: AsyncClient, path: str
) -> None:
    """Todas as rotas da API recebem os headers, mesmo sem autenticacao."""
    response = await client.get(path)

    assert_security_headers(response)
