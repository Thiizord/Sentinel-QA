"""Fixtures compartilhadas da suíte de testes do backend Sentinel QA.

Estratégia de isolamento
-------------------------
Os testes rodam contra um banco PostgreSQL **dedicado** (`sentinel_qa_test`),
separado do banco de desenvolvimento (`sentinel_qa`). O banco de teste é
criado no início da sessão e destruído no fim, o que garante que nenhum teste
toque nos dados reais de desenvolvimento.

O schema é construído com as **migrations do Alembic** (não com
`Base.metadata.create_all`), para que os testes validem o schema exatamente
como ele existe em produção — incluindo os triggers de append-only da tabela
`audit_log`, que `create_all` não criaria.

Limpeza entre testes
--------------------
Após cada teste, todas as tabelas são esvaziadas com TRUNCATE ... CASCADE.
TRUNCATE é necessário (e não DELETE) porque a tabela `audit_log` tem triggers
`BEFORE UPDATE`/`BEFORE DELETE` que bloqueiam a remoção de linhas; TRUNCATE
não dispara esses triggers de linha, mas respeita as foreign keys.

Requisito: o container do postgres precisa estar em execução
(`docker compose up -d postgres`).
"""

import asyncio
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator, Iterator
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# --------------------------------------------------------------------------
# Configuração do banco de teste
# --------------------------------------------------------------------------

# URL do banco de DESENVOLVIMENTO, usada apenas para conectar no servidor e
# criar/destruir o banco de teste. Vem do .env (mesma variável usada pela
# aplicação).
DEV_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://sentinel:dev-only-not-a-real-password@postgres:5432/sentinel_qa",
)

# Nome do banco dedicado aos testes. Nunca colide com o banco de dev.
TEST_DB_NAME = "sentinel_qa_test"

# Tabelas esvaziadas entre os testes, na ordem segura de dependencia de FK.
# O CASCADE cobre as relations que apontam para users e projects.
TABLES_TO_TRUNCATE = "audit_log, project_members, projects, refresh_tokens, users"


def _admin_database_url() -> str:
    """URL de conexão apontando para o banco `postgres` (manutenção).

    Serve para CREATE/DROP DATABASE, que não pode ser executado dentro da
    transação que está conectada ao banco alvo.
    """
    base = DEV_DATABASE_URL.rsplit("/", 1)[0]
    return f"{base}/postgres"


def _test_database_url() -> str:
    """URL de conexão do banco de teste."""
    base = DEV_DATABASE_URL.rsplit("/", 1)[0]
    return f"{base}/{TEST_DB_NAME}"


# --------------------------------------------------------------------------
# Fixtures de escopo de sessao: criacao/destruicao do banco
# --------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_database() -> AsyncGenerator[str, None]:
    """Cria o banco de teste, aplica as migrations e o destrói no final.

    Yields:
        A URL de conexão do banco de teste.
    """
    admin_engine = create_async_engine(
        _admin_database_url(), isolation_level="AUTOCOMMIT"
    )

    try:
        async with admin_engine.connect() as conn:
            # DROP-if-exists: garante estado limpo mesmo após uma execução
            # interrompida no meio.
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"'))
            await conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    finally:
        await admin_engine.dispose()

    # Schema construido pelas migrations reais do Alembic.
    await _run_migrations(_test_database_url())

    try:
        yield _test_database_url()
    finally:
        # Recria o engine contra o banco de admin: o engine original aponta
        # para o banco que acabou de ser destruido.
        cleanup_engine = create_async_engine(
            _admin_database_url(), isolation_level="AUTOCOMMIT"
        )
        try:
            async with cleanup_engine.connect() as conn:
                await conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}"'))
        finally:
            await cleanup_engine.dispose()


async def _run_migrations(test_database_url: str) -> None:
    """Aplica `alembic upgrade head` no banco de teste.

    As migrations são executadas em um **processo separado**, e não via
    `alembic.command.upgrade` dentro deste processo, por dois motivos:

    1. `alembic/env.py` do projeto chama `asyncio.run()` internamente
       (`run_migrations_online`). Invocado de dentro do loop de testes, o
       `asyncio.run()` falha com "asyncio.run() cannot be called from a
       running event loop".
    2. O mesmo `env.py` resolve a URL a partir de `settings.database_url`
       (`get_url()`), ignorando a opção `sqlalchemy.url` do `alembic.ini`.
       Sobrescrever essa opção não teria efeito: as migrations rodariam
       contra o banco de DESENVOLVIMENTO.

    Um subprocesso com a variável `DATABASE_URL` apontando para o banco de
    teste resolve os dois pontos. E exatamente o mesmo comando executado pela
    imagem do backend ao subir, então os testes validam o schema real.

    A execução é delegada a uma thread para não bloquear o event loop.
    """
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    env = os.environ.copy()
    env["DATABASE_URL"] = test_database_url
    env["PYTHONPATH"] = backend_dir + os.pathsep + env.get("PYTHONPATH", "")

    result = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "falha ao aplicar as migrations no banco de teste "
            f"({test_database_url})\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )


# --------------------------------------------------------------------------
# Fixtures de escopo de funcao: engine, sessao e limpeza
# --------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def session_engine(test_database: str) -> AsyncGenerator[Any, None]:
    """Engine assincrona apontada para o banco de teste.

    Vive em escopo de sessao para que o pool de conexoes seja reaproveitado
    entre os testes. Todas as fixtures e todos os testes compartilham o
    **mesmo event loop** (configurado em `pyproject.toml` com
    `asyncio_default_fixture_loop_scope = "session"` e
    `asyncio_default_test_loop_scope = "session"`): uma engine assincrona nao
    pode ser usada a partir de loops diferentes.
    """
    engine = create_async_engine(test_database, pool_pre_ping=True)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_engine(session_engine: Any) -> Any:
    """Engine do banco de teste para uso em um teste."""
    return session_engine


@pytest_asyncio.fixture(autouse=True)
async def clean_database(db_engine: Any) -> AsyncGenerator[None, None]:
    """Esvazia todas as tabelas antes e depois de cada teste.

    Autouse: garante o isolamento entre testes sem que cada arquivo precise
    lembrar de limpar o banco.

    A limpeza ANTES do teste protege contra resíduos de uma execução
    anterior interrompida; a limpeza DEPOIS mantém o banco limpo para o
    próximo teste.
    """
    async with db_engine.begin() as conn:
        await conn.execute(
            text(f"TRUNCATE TABLE {TABLES_TO_TRUNCATE} RESTART IDENTITY CASCADE")
        )

    yield

    async with db_engine.begin() as conn:
        await conn.execute(
            text(f"TRUNCATE TABLE {TABLES_TO_TRUNCATE} RESTART IDENTITY CASCADE")
        )


@pytest_asyncio.fixture
async def db_session(db_engine: Any) -> AsyncGenerator[AsyncSession, None]:
    """Sessao assincrona para seeding direto no banco."""
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        yield session


# --------------------------------------------------------------------------
# Fixture da aplicacao
# --------------------------------------------------------------------------


@pytest.fixture(scope="session")
def app(session_engine: Any) -> Iterator[Any]:
    """Instancia da aplicacao FastAPI apontada para o banco de teste.

    A engine criada em `app.core.database` no momento do import aponta para o
    banco de DESENVOLVIMENTO (e o patch de `os.environ` nao a alcança, porque
    a engine ja foi construida). Por isso a substituicao e feita em nivel de
    **dependency**: `get_db` e sobrescrito para usar a engine do banco de
    teste. Todas as rotas que dependem de `get_db` passam a usar o banco
    correto.

    Alem disso, `app.services.audit.log_event` usa a `async_session_factory`
    de `app.core.database` diretamente (nao passa por `get_db`). Essa
    fabrica tambem precisa apontar para o banco de teste, senao os eventos de
    auditoria seriam gravados no banco de desenvolvimento. Por isso a
    fabrica e substituida por uma que usa a engine de teste.

    A sobrescrita e aplicada via `app.dependency_overrides`, que e o mecanismo
    oficial do FastAPI para substituir dependencies em testes.

    Yields:
        A instancia do FastAPI.
    """
    import app.main as app_main
    import app.services.audit as audit_service
    from app.core.database import get_db

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with AsyncSession(session_engine, expire_on_commit=False) as session:
            yield session

    app_main.app.dependency_overrides[get_db] = _override_get_db

    # O service de auditoria importa `async_session_factory` no namespace do
    # modulo: e preciso substituir o atributo la, e nao no modulo de origem.
    # A substituta e um `async_sessionmaker` de verdade, para manter o mesmo
    # tipo do original.
    original_factory = audit_service.async_session_factory
    audit_service.async_session_factory = async_sessionmaker(
        session_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    try:
        yield app_main.app
    finally:
        app_main.app.dependency_overrides.clear()
        audit_service.async_session_factory = original_factory


@pytest_asyncio.fixture
async def client(app: Any) -> AsyncGenerator[AsyncClient, None]:
    """Cliente HTTP assincrono que fala com a aplicacao em processo.

    Usa `ASGITransport` para chamar a app diretamente, sem subir um servidor
    HTTP — mais rapido e sem depender de portas livres.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as http_client:
        yield http_client


# --------------------------------------------------------------------------
# Helpers de seeding
# --------------------------------------------------------------------------

DEFAULT_PASSWORD = "TestPass123"


async def create_user(
    db_session: AsyncSession,
    *,
    email: str,
    role: str = "viewer",
    password: str = DEFAULT_PASSWORD,
    name: str = "Test User",
    is_active: bool = True,
    token_version: int = 0,
) -> Any:
    """Cria um usuario direto no banco (sem passar pela API).

    Usado para montar cenarios de autorizacao sem depender do fluxo de
    registro, que e opt-in e exige configuracao especifica.
    """
    from app.core.security.password import hash_password
    from app.models.user import User

    user = User(
        email=email.lower().strip(),
        password_hash=hash_password(password),
        name=name,
        role=role,
        is_active=is_active,
        token_version=token_version,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def create_project(
    db_session: AsyncSession,
    *,
    name: str = "Test Project",
    description: str | None = None,
    owner_id: uuid.UUID,
) -> Any:
    """Cria um projeto direto no banco."""
    from app.models.project import Project

    project = Project(
        name=name,
        description=description,
        owner_id=owner_id,
    )
    db_session.add(project)
    await db_session.commit()
    await db_session.refresh(project)
    return project


async def add_member(
    db_session: AsyncSession,
    *,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str = "viewer",
) -> Any:
    """Vincula um usuario a um projeto com papel local."""
    from app.models.membership import ProjectMember

    member = ProjectMember(
        project_id=project_id,
        user_id=user_id,
        role=role,
    )
    db_session.add(member)
    await db_session.commit()
    await db_session.refresh(member)
    return member


async def login(
    client: AsyncClient,
    *,
    email: str,
    password: str = DEFAULT_PASSWORD,
) -> dict[str, Any]:
    """Faz login e devolve o corpo JSON da resposta (access/refresh tokens).

    Levanta AssertionError se o login falhar, para que o teste falhe com
    uma mensagem clara em vez de um KeyError mais adiante.
    """
    response = await client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, (
        f"login falhou para {email}: HTTP {response.status_code} {response.text}"
    )
    return response.json()


def auth_header(access_token: str) -> dict[str, str]:
    """Monta o header Authorization Bearer."""
    return {"Authorization": f"Bearer {access_token}"}


# --------------------------------------------------------------------------
# Fixtures de usuarios prontos
# --------------------------------------------------------------------------


@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession) -> Any:
    """Usuario com papel global admin."""
    return await create_user(
        db_session,
        email="admin@sentinel.example",
        role="admin",
        name="Admin User",
    )


@pytest_asyncio.fixture
async def viewer_user(db_session: AsyncSession) -> Any:
    """Usuario com papel global viewer."""
    return await create_user(
        db_session,
        email="viewer@sentinel.example",
        role="viewer",
        name="Viewer User",
    )


@pytest_asyncio.fixture
async def manager_user(db_session: AsyncSession) -> Any:
    """Usuario com papel global manager."""
    return await create_user(
        db_session,
        email="manager@sentinel.example",
        role="manager",
        name="Manager User",
    )


@pytest_asyncio.fixture
async def admin_token(client: AsyncClient, admin_user: Any) -> str:
    """Access token de um admin."""
    tokens = await login(client, email=admin_user.email)
    return tokens["access_token"]


@pytest_asyncio.fixture
async def viewer_token(client: AsyncClient, viewer_user: Any) -> str:
    """Access token de um viewer."""
    tokens = await login(client, email=viewer_user.email)
    return tokens["access_token"]


@pytest_asyncio.fixture
async def manager_token(client: AsyncClient, manager_user: Any) -> str:
    """Access token de um manager."""
    tokens = await login(client, email=manager_user.email)
    return tokens["access_token"]
