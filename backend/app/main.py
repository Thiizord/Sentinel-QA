from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.v1.admin.audit import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.projects import router as projects_router
from app.api.v1.users import router as users_router

# Importar app.core.config instancia Settings() no import, disparando a
# validacao de configuracao (secret_key, jwt_algorithm, bcrypt_rounds) e
# interrompendo a inicializacao em caso de configuracao invalida.
from app.core import config  # noqa: F401
from app.core.rate_limit import limiter

app = FastAPI(title="Sentinel QA Backend")

# Rate limiting (IAM-05). O limiter vive em app.core.rate_limit para evitar
# import circular entre app.main e o router de auth.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(projects_router)
app.include_router(admin_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
