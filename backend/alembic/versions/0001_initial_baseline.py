"""Baseline inicial do schema (migracao vazia).

Cria somente a tabela de controle `alembic_version`. Nenhuma tabela de
dominio e criada aqui: a primeira migracao com tabelas reais pertence a
IAM-01.

Revision ID: 0001
Revises:
"""

from typing import Sequence, Union

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Baseline vazia: apenas registra a revisao no alembic_version."""
    pass


def downgrade() -> None:
    """Reverte a baseline vazia."""
    pass
