"""Engine, fabrica de sessoes e dependency de sessao do SQLAlchemy assincrono.

A URL configurada e normalizada para o driver asyncpg. O driver e criado no
nivel do modulo (sem conexao eager): a conexao real acontece somente no
primeiro uso, via `get_db`.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings


def get_database_url() -> str:
    """Retorna a URL do banco convertida para o driver assincrono asyncpg.

    Converte `postgresql://` em `postgresql+asyncpg://` (apenas a primeira
    ocorrencia). URLs ja configuradas com `postgresql+asyncpg://` permanecem
    inalteradas.
    """
    url = settings.database_url
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


engine = create_async_engine(get_database_url(), pool_pre_ping=True)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency FastAPI que fornece uma sessao por requisicao.

    A sessao e fechada automaticamente ao fim da requisicao. O controle de
    transacao (commit/rollback) e responsabilidade de quem usa a sessao,
    mantendo esta dependency livre de logica de negocio.
    """
    async with async_session_factory() as session:
        yield session
