# IMPLEMENTATION_ROADMAP.md — Sentinel QA

Este documento define as fases de desenvolvimento, dependências e prioridades. Não contém código de implementação.

## 1. Visão geral das fases

| Fase | Nome | Objetivo | Duração estimada |
|---|---|---|---|
| F1 | Fundação | Repositório, estrutura de pastas, CI básico, Docker Compose, PostgreSQL, Redis | 1 semana |
| F2 | Identidade e Acesso | Autenticação, autorização, RBAC, usuários (FastAPI) | 1 semana |
| F3 | Projetos e Suítes | CRUD de projetos, suítes e casos de teste (FastAPI + SQLAlchemy) | 1 semana |
| F4 | Motor de Execução | Worker Celery, fila Redis, Playwright, ZAP, axe-core, Lighthouse, execução assíncrona | 2 semanas |
| F5 | Resultados e Evidências | Armazenamento de resultados, evidências, relatório básico | 1 semana |
| F6 | Frontend MVP | Dashboard, listagem, execução, visualização de resultados (React + Vite + Tailwind) | 2 semanas |
| F7 | Segurança e Hardening | SSRF, rate limiting, CORS, logs, validação de entrada, restrição de escopo, destrutivo, isolamento, criptografia | 1 semana |
| F8 | MVP Final | Testes de integração (pytest, HTTPX), documentação, release candidato | 1 semana |

**Total estimado:** 10 semanas para MVP funcional.

## 2. Detalhes por fase

### Fase 1 — Fundação
**Objetivo:** Preparar o repositório e a infraestrutura base.
**Tarefas:**
- Estrutura de pastas do repositório (backend, frontend, worker, docker, docs).
- Docker Compose com backend (FastAPI), frontend, PostgreSQL, Redis, worker Celery.
- CI básico (lint, build, test vazio).
- README do repositório (não modificar o README.md do repositório principal).
**Critério de aceite:** `docker compose up` sobe todos os serviços sem erro.
**Dependências:** Nenhuma.

### Fase 2 — Identidade e Acesso
**Objetivo:** Usuários podem se cadastrar, logar e ter sessão válida, com controle de acesso e auditoria básica.
**Tarefas:**
- Modelo `users` no PostgreSQL via SQLAlchemy (incluindo coluna `token_version`).
- Modelo `refresh_tokens` (sessões de refresh, hash SHA-256, rotação e revogação).
- Endpoints de registro, login, logout, refresh (FastAPI + Pydantic).
- Geração e validação de JWT (access token stateless, 15 min).
- Hash de senha com bcrypt (fator de custo ≥ 12).
- Middleware/Dependency de autenticação (validação de JWT + `token_version`).
- RBAC global básico (admin, manager, viewer).
- Rate limiting em `/auth/login` (D-3).
- Tabela `audit_log` mínima + service (append-only, D-2).
- Bootstrap do primeiro admin quando registro público está desabilitado (D-1).
**Critério de aceite:** Usuário se cadastra (ou é criado via bootstrap), faz login, recebe access + refresh tokens, acessa rota protegida, rotaciona revoga sessão, e é rejeitado sem token ou com papel insuficiente.
**Dependências:** Fase 1.
**Detalhamento da decomposição IAM-00 a IAM-12 e FE-01 a FE-03:** ver ADR-002 (tabela de rastreabilidade).

**Status das subtarefas IAM (Fase 2):**

| Subtarefa | Status | Commit (sentinel-minimax) |
|---|---|---|
| IAM-00 — Persistência (SQLAlchemy + Alembic) | concluído | `dd213bb` |
| IAM-01 — Modelos `users` + `refresh_tokens` | concluído | `9b99b9d` |
| IAM-02 — Hash de senha com bcrypt | concluído | `83a40d1` |
| IAM-03 — Bootstrap do primeiro admin | concluído | `075827a` |
| IAM-04 — `POST /auth/register` | concluído | `c027632` |
| IAM-05 — Login, JWT access/refresh com rotação + rate limit | concluído | `6a3fe96` |
| IAM-06 — `get_current_user`, claim `tv`, `GET /auth/me` | concluído | `0610c81` |
| IAM-07 — RBAC global (`require_roles`, `require_permission`), `GET /users` | concluído | `4622e79` |
| TASK-011 (esqueleto) — `projects` + `project_members` + migração + seed | concluído | `1b4b58e` |
| IAM-08 — `require_project_access`, `GET /projects`, `GET /projects/{id}` | concluído | `e30b268` |
| IAM-09 | absorvido pelo IAM-05 | — |
| IAM-10 — Auditoria append-only, `GET /admin/audit` | concluído | `ca14012` |
| IAM-11 — `GET /users/me` + CRUD de usuários (soft delete) | concluído | `4509178` |
| IAM-12 — CORS + security headers | concluído | `47aa134` |
| FE-01 | pendente | — |
| FE-02 | pendente | — |
| FE-03 | pendente | — |

### Fase 3 — Projetos e Suítes
**Objetivo:** Gerenciar projetos, suítes de teste e casos de teste.
**Tarefas:**
- Modelos `projects`, `project_members`, `test_suites`, `test_cases` via SQLAlchemy. Nota: o esqueleto de TASK-011 (`projects` + `project_members` + migração + seed) é antecipado para a Fase 2 como pré-requisito do IAM-08; a lógica de negócio completa de TASK-011 permanece na Fase 3.
- CRUD completo via API REST (FastAPI).
- Validação de URL de alvo (pré-controle SSRF) com Pydantic.
- Campo `destructive` em `test_suites`.
- Associação de usuário proprietário e membros.
**Critério de aceite:** Criar projeto, adicionar suíte funcional e de segurança, adicionar casos, listar e editar.
**Dependências:** Fase 2.

### Fase 4 — Motor de Execução
**Objetivo:** Executar suítes de forma assíncrona com Celery + Redis e motores de teste.
**Tarefas:**
- Modelo `executions` e `execution_results` via SQLAlchemy.
- Configurar Celery com Redis como broker.
- Worker Celery que consome tasks e dispara Playwright (funcional), ZAP (segurança), axe-core (acessibilidade), Lighthouse (desempenho) via CLI.
- Controle de timeout e status da execução.
- Captura de saída e código de retorno do motor.
**Critério de aceite:** Submeter suíte para execução, acompanhar status pendente→running→completed, ver resultado no PostgreSQL.
**Dependências:** Fase 3.

### Fase 5 — Resultados e Evidências
**Objetivo:** Armazenar e consultar resultados e evidências de execução.
**Tarefas:**
- Modelo `evidence` via SQLAlchemy.
- Armazenamento de screenshots, vídeos, logs, relatórios de scanner no sistema de arquivos local.
- Endpoint de consulta de resultados por execução (FastAPI).
- Endpoint de download de evidência (FastAPI).
- Relatório consolidado simples (passou/falhou/erro).
**Critério de aceite:** Após execução, resultados e evidências estão disponíveis via API.
**Dependências:** Fase 4.

### Fase 6 — Frontend MVP
**Objetivo:** Interface para usuários operarem a plataforma.
**Tarefas:**
- Tela de login e cadastro (React + TypeScript + Vite + Tailwind CSS).
- Dashboard de projetos.
- Criação e edição de suítes e casos.
- Disparo de execução e acompanhamento de status.
- Visualização de resultados e download de evidências.
**Critério de aceite:** Usuário realiza fluxo completo: login → criar projeto → criar suíte → executar → ver resultados.
**Dependências:** Fases 2, 3, 4, 5.

### Fase 7 — Segurança e Hardening
**Objetivo:** Aplicar controles de segurança restantes antes do MVP. (Rate limiting em `/auth/login`, auditoria mínima, CORS e security headers já foram entregues na Fase 2 — IAM-05, IAM-10 e IAM-12 — ver ADR-002, decisões D-2 e D-3.)
**Tarefas:**
- Validação SSRF (bloqueio de IPs privados, allowlist).
- CORS (FastAPI).
- Security headers (FastAPI middleware).
- Sanitização de entrada e saída (Pydantic).
- Logs sem dados sensíveis.
- Restrição de escopo de execução (domínio do projeto).
- Confirmação de testes destrutivos no frontend.
- Isolamento de execução (task Celery isolada).
- Criptografia de credenciais de aplicações alvo (AES-256).
**Critério de aceite:** Testes de segurança automatizados (OWASP ZAP contra a própria API em ambiente isolado) não encontram vulnerabilidades críticas.
**Dependências:** Todas as fases anteriores.

### Fase 8 — MVP Final
**Objetivo:** Validar o MVP e preparar release candidato.
**Tarefas:**
- Testes de ponta a ponta (pytest + HTTPX contra a API FastAPI).
- Documentação de usuário básica.
- Ajustes de desempenho e bugs críticos.
- Release candidato (versão 1.0.0-MVP).
**Critério de aceite:** MVP demonstrável para stakeholders.
**Dependências:** Todas as fases anteriores.

## 3. Dependências entre fases

```
F1 → F2 → F3 → F4 → F5 → F6
                  ↘    ↗
                    F7
                  ↗    ↘
                F8 ←────
```

F7 depende de F1-F6 (precisa da aplicação completa para aplicar hardening).
F8 depende de F1-F7.

## 4. Prioridades

| Prioridade | Item | Motivo |
|---|---|---|
| P0 | Autenticação e RBAC (FastAPI) | Segurança básica obrigatória |
| P0 | Execução de suítes funcionais (Playwright) | Valor central do produto |
| P0 | Prevenção SSRF | Risco de segurança crítico |
| P1 | Execução de suítes de segurança (ZAP) | Diferenciador do produto |
| P1 | Relatórios e evidências | Necessário para auditoria |
| P2 | Frontend completo (React + Vite + Tailwind) | MVP demonstrável |
| P2 | Docker Compose (PostgreSQL + Redis + Celery) | Facilidade de instalação |
| P3 | Agendamento de execuções | Pós-MVP |
| P3 | Integração CI/CD nativa | Pós-MVP |

## 5. Marco de entrega do MVP

O MVP será considerado concluído quando:
1. Usuário pode se cadastrar e logar.
2. Usuário cria um projeto com URL de alvo válida.
3. Usuário cria uma suíte funcional e/ou de segurança.
4. Usuário dispara a execução e acompanha o status.
5. Usuário visualiza resultados e baixa evidências.
6. Controles de segurança (SSRF, rate limiting, CORS) estão ativos.
7. Não há integração com IA no produto.

---