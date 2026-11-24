from fastapi import FastAPI

# Importar app.core.config instancia Settings() no import, disparando a
# validacao de configuracao (secret_key, jwt_algorithm, bcrypt_rounds) e
# interrompendo a inicializacao em caso de configuracao invalida.
from app.core import config  # noqa: F401

app = FastAPI(title="Sentinel QA Backend")


@app.get("/health")
async def health():
    return {"status": "ok"}
