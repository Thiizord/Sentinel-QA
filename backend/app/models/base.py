"""Base declarativa do SQLAlchemy 2.x.

Nenhum modelo concreto e definido aqui: os modelos de dominio pertencem as
tarefas subsequentes (IAM-01 em diante).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
