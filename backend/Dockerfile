FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY alembic.ini .
COPY alembic ./alembic
# pyproject.toml carrega a configuracao do pytest (asyncio_mode = "auto") e
# do ruff/mypy. Sem ele no container, o pytest roda em modo STRICT e os
# testes async nao sao coletados.
COPY pyproject.toml .
# A suite de testes roda DENTRO do container (etapa 11 do run-ci.ps1):
# o PostgreSQL nao publica a porta 5432 no host (decisao D-7 do ADR-002),
# entao o unico caminho de rede para o banco e a rede interna do Compose.
COPY conftest.py .
COPY tests ./tests
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
