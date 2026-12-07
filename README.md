# 🛡️ Sentinel QA

Plataforma independente para **automação de testes de qualidade** (QA Automation) e **testes de segurança web** (Web Security Testing).

O produto é entregue como uma aplicação **autônoma**, implantada sob o controle do cliente, sem dependência de serviços externos.

> ℹ️ **Produto sem IA.** Nenhum modelo de IA está embutido na plataforma, nas suas dependências ou exposto aos usuários finais. O Sentinel QA é uma ferramenta determinística, auditável e reprodutível.

---

## 📖 Índice

- [🎯 O que é](#-o-que-é)
- [🧱 Stack tecnológica](#-stack-tecnológica)
- [🏗️ Arquitetura](#-arquitetura)
- [🚀 Começando](#-começando)
- [🔐 Autenticação e autorização](#-autenticação-e-autorização)
- [📡 API](#-api)
- [📊 Status atual](#-status-atual)
- [🧪 Testes e CI](#-testes-e-ci)
- [🔒 Segurança](#-segurança)
- [📁 Estrutura do repositório](#-estrutura-do-repositório)
- [📚 Documentação](#-documentação)
- [🗺️ Roadmap](#-roadmap)

---

## 🎯 O que é

O Sentinel QA centraliza, em um só lugar, o ciclo completo de qualidade de uma aplicação web alvo:

| Capacidade | Descrição |
|---|---|
| 🧪 **Testes funcionais** | Suítes E2E executadas pelo Playwright, com captura nativa de evidências. |
| 🛡️ **Testes de segurança** | Scanning automatizado de vulnerabilidades web com OWASP ZAP. |
| ♿ **Acessibilidade** | Verificação automatizada com axe-core. |
| ⚡ **Desempenho** | Auditoria de desempenho, boas práticas e SEO com Lighthouse. |
| 📄 **Evidências** | Screenshots, vídeos, logs e relatórios de scanner vinculados a cada execução. |
| 🔗 **Rastreabilidade** | Do requisito ao caso de teste, à execução, ao resultado e à evidência. |

Os testes rodam de forma **assíncrona e isolada**: a API enfileira jobs, o worker executa os motores em processos separados e o usuário acompanha o status em tempo real sem travar a interface.

---

## 🧱 Stack tecnológica

| Camada | Tecnologia |
|---|---|
| 🎨 Frontend | React 18 · TypeScript · Vite · Tailwind CSS |
| ⚙️ Backend | Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 (async) |
| 🔐 Autenticação | JWT (HS256) · bcrypt · RBAC global |
| 🗄️ Banco de dados | PostgreSQL 16 · Alembic |
| 📬 Fila de jobs | Redis 7 · Celery 5 |
| 🧪 Motores | Playwright · OWASP ZAP · axe-core · Lighthouse |
| 📦 Containerização | Docker · Docker Compose |
| ✅ Testes | pytest · pytest-asyncio · httpx |

---

## 🏗️ Arquitetura

Monólito modular: frontend e API conversam de forma síncrona (REST/JSON); a API e os motores de execução conversam de forma assíncrona (Celery/Redis).

```
┌───────────────┐    REST/JSON    ┌────────────────────┐
│   Frontend    │ ◄═════════════► │    Backend (API)   │
│ React + TS    │                 │ Python + FastAPI   │
└───────────────┘                 └─────────┬──────────┘
                                           │ Celery / Redis (async)
                                           ▼
┌───────────────┐   processo/CLI  ┌────────────────────┐
│  Motores de   │ ◄═════════════► │   Worker Celery    │
│  Execução     │  Playwright/ZAP │    (orquestração)  │
└───────────────┘                 └─────────┬──────────┘
                                           ▼
                                ┌────────────────────┐
                                │     PostgreSQL     │
                                └────────────────────┘
```

---

## 🚀 Começando

### Pré-requisitos

- 🐳 Docker Desktop (ou Docker Engine + Compose v2)
- 🧰 Python 3.12 e Node.js 20 para o CI local

### 1️⃣ Configure o ambiente

```bash
cp .env.example .env
```

O arquivo `.env` guarda as credenciais de desenvolvimento e **nunca deve ser versionado** — a regra já está no `.gitignore`.

### 2️⃣ Suba a stack

```bash
docker compose up -d --build
```

Cinco serviços sobem — `backend`, `frontend`, `postgres`, `redis` e `worker` — todos com healthcheck próprio:

| Serviço | URL |
|---|---|
| 🌐 Frontend | http://localhost:5173 |
| ⚙️ API (Swagger) | http://localhost:8000/docs |
| ❤️ Health check | http://localhost:8000/health |

> 🔒 O PostgreSQL e o Redis **não publicam portas no host** (decisão D-7 do ADR-002): só são alcançáveis pela rede interna do Compose.

### 3️⃣ Crie o primeiro administrador

O registro público é opt-in e vem desabilitado por padrão. O primeiro admin é criado por comando explícito e idempotente:

```bash
docker compose exec \
  -e ADMIN_EMAIL=admin@sentinel.example \
  -e ADMIN_PASSWORD='<escolha-uma-senha-forte-aqui>' \
  backend python -m app.scripts.bootstrap_admin
```

> 🔐 **Escolha a sua senha.** O comando é idempotente: rodá-lo de novo com o mesmo e-mail não altera a senha existente. Em produção, o `config.py` rejeita valores que começam com `dev-only`.

### 4️⃣ Entre

Acesse http://localhost:5173 e autentique-se com as credenciais que você definiu no passo anterior. O fluxo **login → dashboard → logout** já consome a API real.

---

## 🔐 Autenticação e autorização

| Mecanismo | Implementação |
|---|---|
| 🔑 Access token | JWT HS256, stateless, validade de 15 minutos. |
| 🔄 Refresh token | Opaco, armazenado apenas como hash SHA-256, com **rotação a cada uso**. |
| 🚫 Revogação em massa | Claim `tv` compared com `users.token_version` — desativar um usuário invalida todas as sessões abertas. |
| 👥 RBAC global | Três papéis (`admin`, `manager`, `viewer`) e um catálogo de 9 permissões. |
| 🔍 Anti-enumeração | Projeto inexistente e projeto sem acesso devolvem o mesmo **404** — nunca 403. |
| 📝 Auditoria | Log **append-only** protegido por triggers de banco (`BEFORE UPDATE` / `BEFORE DELETE`). |

---

## 📡 API

Rotas já implementadas:

| Método | Rota | Acesso |
|---|---|---|
| `POST` | `/auth/register` | Opt-in (`AUTH_ALLOW_REGISTRATION`) |
| `POST` | `/auth/login` | Público, com rate limit |
| `POST` | `/auth/refresh` | Rotation + detecção de reuso |
| `POST` | `/auth/logout` | Revoga a família de sessões |
| `GET` | `/auth/me` | Autenticado |
| `GET` | `/users/me` | Autenticado |
| `GET` | `/users` | `user:read` |
| `GET` | `/users/{user_id}` | `user:read` |
| `POST` | `/users` | `user:create` |
| `PATCH` | `/users/{user_id}` | `user:update` |
| `DELETE` | `/users/{user_id}` | `user:deactivate` (soft delete) |
| `GET` | `/projects` | Autenticado |
| `GET` | `/projects/{project_id}` | Membro ou admin |
| `GET` | `/admin/audit` | `audit:read` |
| `GET` | `/health` | Público |

A documentação interativa fica em http://localhost:8000/docs.

---

## 📊 Status atual

| Fase | Nome | Estado |
|---|---|---|
| F1 | Fundação | ✅ Concluída |
| F2 | Identidade e Acesso | ✅ Concluída — IAM-00 a IAM-12 |
| F2 | Frontend mínimo (FE-01 / FE-02) | ✅ Concluído — login, dashboard, logout |
| F3 | Projetos e Suítes | 🚧 Em andamento |
| F4 | Motor de Execução | ⏳ Planejada |
| F5 | Resultados e Evidências | ⏳ Planejada |
| F6 | Frontend MVP | ⏳ Planejada |
| F7 | Segurança e Hardening | ⏳ Planejada |
| F8 | MVP Final | ⏳ Planejada |

**Entregue até agora:** API de identidade e acesso completa (13 endpoints), RBAC global com auditoria append-only, 89 testes automatizados e SPA React com autenticação funcionando ponta a ponta.

---

## 🧪 Testes e CI

A suíte de testes do backend roda contra um **banco PostgreSQL dedicado** (`sentinel_qa_test`), criado e destruído a cada execução — o banco de desenvolvimento nunca é tocado. O schema é construído pelas **migrations reais do Alembic**, e não por `create_all`, para que os triggers de append-only sejam validados de verdade.

```bash
# Suíte completa (dentro do container, pois o banco não expõe porta no host)
docker compose run --rm --no-deps -T backend pytest tests/ -q

# CI local completo: lint, tipos, build e testes
pwsh run-ci.ps1
```

O `run-ci.ps1` executa 11 etapas encadeadas: ruff check, ruff format, mypy, validação do Compose, build da imagem, instalação e lint do frontend, `tsc --noEmit`, build do Vite e a suíte pytest.

---

## 🔒 Segurança

Controles já em vigor:

- 🔑 Senhas com hash **bcrypt** (custo ≥ 12) — nunca em texto plano.
- 🚦 Rate limiting em `POST /auth/login`.
- 🛡️ Security headers em **todas** as respostas, inclusive de erro.
- 🌐 CORS com lista explícita de origens — `"*"` é rejeitado na configuração.
- 📜 Log de auditoria **append-only**, garantido por triggers do banco.
- 🔒 Segredos fora do repositório, via `.env` e variáveis de ambiente.

Detalhes e justificativas de cada decisão em [`SECURITY_DESIGN.md`](SECURITY_DESIGN.md) e no ADR-002.

---

## 📁 Estrutura do repositório

```
.
├── backend/          # API FastAPI: rotas, models, serviços e testes
│   ├── app/
│   │   ├── api/      # routers v1 e dependencies de autorização
│   │   ├── core/     # config, segurança, banco, rate limit
│   │   ├── models/   # models SQLAlchemy
│   │   ├── schemas/  # schemas Pydantic
│   │   ├── services/ # regras de negócio
│   │   └── middleware/
│   ├── alembic/      # migrations
│   └── tests/        # 89 testes (pytest)
├── frontend/         # SPA React + Vite + Tailwind
├── worker/           # worker Celery e tasks de execução
├── docs/             # documentação técnica
└── docker-compose.yml
```

---

## 📚 Documentação

| Documento | Conteúdo |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Visão da arquitetura, stack oficial e decisões técnicas (DEC-01 a DEC-12). |
| [`MODULES.md`](MODULES.md) | Módulos, responsabilidades, limites e interfaces. |
| [`DATA_MODEL.md`](DATA_MODEL.md) | Entidades, relacionamentos e decisões de modelagem. |
| [`SECURITY_DESIGN.md`](SECURITY_DESIGN.md) | Modelo de ameaça e controles de segurança. |
| [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md) | Fases, dependências, prioridades e rastreabilidade. |
| [`TASKS.md`](TASKS.md) | Decomposição em tarefas verificáveis, com critério de aceite. |
| [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md) | Visão, objetivos, escopo e princípios do projeto. |

> 📌 Os documentos acima estão na branch `ai/nemotron`, que será publicada no repositório remoto junto com `main` e `ai/minimax`.

---

## 🗺️ Roadmap

```mermaid
F1 ✅ → F2 ✅ → F3 🚧 → F4 ⏳ → F5 ⏳ → F6 ⏳
                ↘         ↗
                  F7 ⏳
                ↗         ↘
              F8 ⏳ ←────
```

**Estimativa de 10 semanas** para o MVP funcional. Critérios de aceite por fase em [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md).

---

## 📄 Licença

Projeto em desenvolvimento. Todos os direitos reservados.

---

<div align="center">

**🛡️ Sentinel QA** — *Qualidade e segurança web, sob o seu controle.*

</div>
