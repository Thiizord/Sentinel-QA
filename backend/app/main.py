from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.v1.admin.audit import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.projects import router as projects_router
from app.api.v1.users import router as users_router

# Importar app.core.config instancia Settings() no import, disparando a
# validacao de configuracao (secret_key, jwt_algorithm, bcrypt_rounds,
# cors_origins) e interrompendo a inicializacao em caso de configuracao
# invalida.
from app.core.config import settings
from app.core.rate_limit import limiter
from app.middleware.security import SecurityHeadersMiddleware

app = FastAPI(title="Sentinel QA Backend")

# Rate limiting (IAM-05). O limiter vive em app.core.rate_limit para evitar
# import circular entre app.main e o router de auth.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS (IAM-12). O middleware só é adicionado quando há origens configuradas:
# sem CORS_ORIGINS a aplicação bloqueia cross-origin por padrão, que é o
# comportamento seguro.
#
# Nota sobre a ordem: no Starlette, o ÚLTIMO middleware adicionado é o mais
# externo (add_middleware insere no início da lista). O CORS é adicionado
# primeiro e os security headers depois, de modo que os security headers
# fiquem por fora do CORS: assim eles também cobrem a resposta de preflight
# OPTIONS, que o CORSMiddleware intercepta e devolve sem chamar os middlewares
# internos.
cors_origins = settings.cors_origins_list
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

# Security headers (IAM-12). São o middleware mais externo: cobrem todas as
# respostas, inclusive as de erro 4xx/5xx e o preflight de CORS.
# HSTS só é enviado em produção.
app.add_middleware(
    SecurityHeadersMiddleware,
    hsts=(settings.app_env == "production"),
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(projects_router)
app.include_router(admin_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
