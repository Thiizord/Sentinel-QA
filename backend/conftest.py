"""Configuracao de ambiente para a suite de testes.

Este arquivo vive na RAIZ do backend (fora de `tests/`) e e importado pelo
pytest **antes** de qualquer modulo da aplicacao.

Por que e necessario
--------------------
`app.core.config` instancia `Settings()` no momento do import do modulo. Como
`secret_key` e um campo obrigatorio, o import falha quando a variavel de
ambiente nao existe. Um `conftest.py` dentro de `tests/` seria importado tarde
 demais: os modulos da aplicacao ja teriam sido carregados durante a coleta.

Definir as variaveis aqui garante que o primeiro import de `app.*` ja encontre
um ambiente valido.

O banco apontado aqui e o de DESENVOLVIMENTO: ele e usado apenas para criar e
destruir o banco de teste dedicado (`sentinel_qa_test`), tarefa do
`tests/conftest.py`.
"""

import os

# Chave de assinatura usada apenas durante os testes. Nao e um segredo real:
# vale apenas para o processo de teste, que nao expoe a API em rede.
os.environ.setdefault(
    "SECRET_KEY",
    "test-only-secret-key-not-valid-in-production-000000",
)

# Banco de desenvolvimento: usado para CREATE/DROP DATABASE do banco de teste.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://sentinel:dev-only-not-a-real-password@postgres:5432/sentinel_qa",
)

# O registro publico e opt-in e nao interfere nos testes de autorizacao.
# Desabilitado explicitamente para que o comportamento seja deterministico.
os.environ.setdefault("AUTH_ALLOW_REGISTRATION", "false")

# CORS com uma origem local, para que os testes de preflight sejam coerentes
# com o middleware de CORS.
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

# Custo de bcrypt: usa o MINIMO aceito pela validacao de producao (12).
# A validacao em `config.py` exige >= 12 e nao e afrouxada para os testes:
# um custo menor invalidaria a garantia que o limite existe para dar.
os.environ.setdefault("BCRYPT_ROUNDS", "12")
