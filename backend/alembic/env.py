"""Ambiente do Alembic — modo assincrono (asyncpg).

A URL do banco nunca e codificada neste arquivo: ela e resolvida a partir de
app.core.config.settings (variavel de ambiente DATABASE_URL).
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import settings
from app.models.base import Base

# Objeto Config do Alembic, com acesso aos valores do alembic.ini.
config = context.config

# Configura o logging a partir do arquivo .ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadados alvo para suporte a autogenerate.
target_metadata = Base.metadata


def get_url() -> str:
    """Retorna a URL assincrona do banco, derivada de settings."""
    url = settings.database_url
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def run_migrations_offline() -> None:
    """Executa as migracoes em modo offline (sem conexao com o banco)."""
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Executa as migracoes em uma conexao sincrona fornecida pelo engine."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Cria o engine assincrono e executa as migracoes."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Ponto de entrada do modo online."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
