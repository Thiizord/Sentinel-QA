# Sentinel QA

Plataforma self-hosted de QA e segurança de aplicações web, com engine determinístico, evidências reproduzíveis e scores separados por domínio — sem IA integrada.

## O que é

Sentinel QA é uma plataforma web para testar aplicações autorizadas. Reúne QA funcional, segurança, testes de API, performance, acessibilidade, regressão e relatórios com evidências.

O produto é independente e **não terá integração com Inteligência Artificial (IA)** como parte de sua entrega ou funcionamento. O Sentinel QA é determinístico, auditável e reproduzível.

## Stack

| Camada | Tecnologia |
|---|---|
| Frontend | React + TypeScript + Vite + Tailwind CSS |
| Backend | Python + FastAPI + SQLAlchemy + Pydantic |
| Banco de dados | PostgreSQL |
| Fila assíncrona | Redis + Celery |
| Testes do backend | pytest + HTTPX |
| Infraestrutura | Docker + Docker Compose |

## Status atual

**Backend completo (Fase 2)** — 89 testes automatizados:

- Autenticação JWT híbrida (access stateless + refresh opaco com rotação)
- RBAC em dois níveis (global + por projeto)
- Auditoria append-only com triggers PostgreSQL
- CRUD de usuários com soft delete
- CORS + security headers

**Frontend React mínimo (FE-01/FE-02):**

- Login, dashboard, logout
- Guarda de rota
- Client HTTP com interceptor de refresh
- Consome a API real via proxy nginx

**Endpoints disponíveis:**

/auth/*  /users  /users/me  /users/{id}  /projects  /projects/{id}  /admin/audit  /health

**Em desenvolvimento (Fase 3):**

- test_suites, test_cases, executions, results, evidence
- Dashboard completo de projetos e execuções
- Execution engine (workers Celery + Playwright + OWASP ZAP)

## Como rodar

### Pré-requisitos

- Docker Desktop

### Subir a stack

```bash
cp .env.example .env
docker compose up -d --build
```

### Verificar os serviços

| Serviço | URL |
|---|---|
| Frontend | http://localhost:5173 |
| API (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

O PostgreSQL e o Redis não publicam portas no host: são alcançáveis apenas pela rede interna do Compose.

### Criar o primeiro administrador

O registro público vem desabilitado por padrão. O primeiro admin é criado por comando explícito e idempotente:

```bash
docker compose exec \
  -e ADMIN_EMAIL=admin@sentinel.example \
  -e ADMIN_PASSWORD='<escolha-uma-senha-forte-aqui>' \
  backend python -m app.scripts.bootstrap_admin
```

O comando é idempotente: rodá-lo de novo com o mesmo e-mail não altera a senha existente.

## Autenticação e autorização

| Mecanismo | Implementação |
|---|---|
| Access token | JWT HS256, stateless, validade de 15 minutos. |
| Refresh token | Opaco, armazenado apenas como hash SHA-256, com rotação a cada uso. |
| Revogação em massa | Claim `tv` comparado com `users.token_version` — desativar um usuário invalida todas as sessões abertas. |
| RBAC global | Três papéis (`admin`, `manager`, `viewer`) e um catálogo de 9 permissões. |
| Anti-enumeração | Projeto inexistente e projeto sem acesso devolvem o mesmo **404** — nunca 403. |
| Auditoria | Log **append-only** protegido por triggers de banco (`BEFORE UPDATE` / `BEFORE DELETE`). |

## API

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

## Testes e CI

A suíte de testes do backend roda contra um banco PostgreSQL dedicado (`sentinel_qa_test`), criado e destruído a cada execução — o banco de desenvolvimento nunca é tocado. O schema é construído pelas migrations reais do Alembic, não por `create_all`, para que os triggers de append-only sejam validados de verdade.

```bash
# Suíte completa (dentro do container, pois o banco não expõe porta no host)
docker compose run --rm --no-deps -T backend pytest tests/ -q

# CI local completo: lint, tipos, build e testes
pwsh run-ci.ps1
```

O `run-ci.ps1` executa 11 etapas encadeadas: ruff check, ruff format, mypy, validação do Compose, build da imagem, instalação e lint do frontend, `tsc --noEmit`, build do Vite e a suíte pytest.

## Segurança

Controles já em vigor:

- Senhas com hash **bcrypt** (custo ≥ 12) — nunca em texto plano.
- Rate limiting em `POST /auth/login`.
- Security headers em **todas** as respostas, inclusive de erro.
- CORS com lista explícita de origens — `"*"` é rejeitado na configuração.
- Log de auditoria **append-only**, garantido por triggers do banco.
- Segredos fora do repositório, via `.env` e variáveis de ambiente.

Detalhes e justificativas de cada decisão em [`SECURITY_DESIGN.md`](SECURITY_DESIGN.md) e no ADR-002.

## Estrutura do repositório

```
.
├── backend/           # API FastAPI: rotas, models, serviços e testes
│   ├── app/           # api, core, models, schemas, services, middleware
│   ├── alembic/       # migrations
│   └── tests/         # 89 testes (pytest)
├── frontend/          # SPA React + Vite + Tailwind
├── worker/            # worker Celery e tasks de execução
├── docs/              # documentação técnica
└── docker-compose.yml
```

## Documentação

| Documento | Conteúdo |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Visão da arquitetura, stack oficial e decisões técnicas (DEC-01 a DEC-12). |
| [`MODULES.md`](MODULES.md) | Módulos, responsabilidades, limites e interfaces. |
| [`DATA_MODEL.md`](DATA_MODEL.md) | Entidades, relacionamentos e decisões de modelagem. |
| [`SECURITY_DESIGN.md`](SECURITY_DESIGN.md) | Modelo de ameaça e controles de segurança. |
| [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md) | Fases, dependências, prioridades e rastreabilidade. |
| [`TASKS.md`](TASKS.md) | Decomposição em tarefas verificáveis, com critério de aceite. |
| [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md) | Visão, objetivos, escopo e princípios do projeto. |

> Os documentos técnicos estarão publicados no repositório remoto, nas branches de documentação e implementação.

## Roadmap

| Fase | Nome | Estado |
|---|---|---|
| F1 | Fundação | Concluída |
| F2 | Identidade e Acesso | Concluída — IAM-00 a IAM-12 |
| F2 | Frontend mínimo (FE-01 / FE-02) | Concluído — login, dashboard, logout |
| F3 | Projetos e Suítes | Em desenvolvimento |
| F4 | Motor de Execução | Planejada |
| F5 | Resultados e Evidências | Planejada |
| F6 | Frontend MVP | Planejada |
| F7 | Segurança e Hardening | Planejada |
| F8 | MVP Final | Planejada |

**Entregue até agora:** API de identidade e acesso completa (13 endpoints), RBAC global com auditoria append-only, 89 testes automatizados e SPA React com autenticação funcionando ponta a ponta.

Critérios de aceite por fase em [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md).

## Licença

Projeto em desenvolvimento. Todos os direitos reservados.

---

**Sentinel QA** — Qualidade e segurança web, sob o seu controle.
