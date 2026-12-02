"""Middleware de cabeçalhos de segurança.

Adiciona a todas as respostas HTTP os cabeçalhos que reduzem a superfície de
ataque do navegador:

- X-Content-Type-Options: impede que o navegador interprete a resposta como
  um tipo diferente do declarado.
- X-Frame-Options: impede que a resposta seja embutida em um iframe
  (clickjacking).
- Referrer-Policy: limita o vazamento da URL para terceiros.
- Content-Security-Policy: política básica (default-src 'self').
- Permissions-Policy: desabilita APIs de navegador sensíveis.

HSTS (Strict-Transport-Security) só é enviado quando explicitamente ligado,
o que ocorre apenas em produção.

CSRF e cookies não são tratados aqui: dependem da migração do refresh token
para cookie httpOnly, prevista para a FE-02.

O `type: ignore[import-not-found]` nos imports de starlette segue o mesmo
padrão do resto do projeto: o virtualenv do CI instala somente ruff e mypy,
sem as dependências de aplicação, e a checagem de tipos deve se limitar à
consistência do código do projeto.
"""

from starlette.middleware.base import (  # type: ignore[import-not-found]
    BaseHTTPMiddleware,
)
from starlette.types import ASGIApp  # type: ignore[import-not-found]


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adiciona cabeçalhos de segurança a todas as respostas."""

    def __init__(self, app: ASGIApp, hsts: bool = False) -> None:
        super().__init__(app)
        self.hsts = hsts

    async def dispatch(self, request, call_next):
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'"
        )
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )

        if self.hsts:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        return response
