from fastapi import FastAPI

from app.api.v1.auth import router as auth_router

# Importar app.core.config instancia Settings() no import, disparando a
# validacao de configuracao (secret_key, jwt_algorithm, bcrypt_rounds) e
# interrompendo a inicializacao em caso de configuracao invalida.
from app.core import config  # noqa: F401

app = FastAPI(title="Sentinel QA Backend")

app.include_router(auth_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
