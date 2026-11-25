# ADR-002 — Decisões de implementação IAM Fase 2

**Status:** aceito  
**Data:** 2026-11-24

## Contexto

O assessment IAM (ADR-001) propôs uma decomposição da Fase 2 em subtarefas IAM-00 a IAM-12 + FE-01 a FE-03, com modelo JWT híbrido e RBAC em dois níveis. Sete decisões (D-1 a D-7) estavam pendentes e foram respondidas pelo usuário. Este ADR formaliza cada decisão com rationale, consequências e alternativas consideradas.

## Decisão D-1 — Registro público desabilitado por padrão

**Decisão:** `AUTH_ALLOW_REGISTRATION=false` por padrão. Se habilitado, novo usuário recebe sempre `role=viewer`.

**Rationale:** Evita criação não intencional de contas com privilégios elevados. O primeiro admin deve ser criado via seed/CLI (bootstrap), não por registro aberto.

**Consequências:**
- Com registro desabilitado, não há "primeiro usuário vira admin" automático; necessário mecanismo de bootstrap (`ADMIN_EMAIL`/`ADMIN_PASSWORD`).
- Com registro habilitado, todo novo usuário é `viewer` (nível mínimo), reduzindo superfície de privilégio.

**Alternativas consideradas:**
- Registro aberto com `role=viewer` por padrão: rejeitado por risco de criação de contas não controladas.
- Registro aberto com aprovação manual: rejeitado por adicionar complexidade operacional ao MVP.

## Decisão D-2 — Auditoria antecipada para a Fase 2

**Decisão:** Tabela `audit_log` mínima + service já na Fase 2 (não aguardar Fase 7).

**Rationale:** Auditoria de quem executou o quê é um controle de segurança básico; antecipá-la alinha o MVP ao princípio "segurança por design" (`PROJECT_CONTEXT.md`).

**Consequências:**
- `DATA_MODEL.md` deve incluir a tabela `audit_log` (apêndice, status "proposto, Fase 2, ainda não implementado").
- Exige restrição de banco para imutabilidade (apenas `INSERT`/`SELECT` para o papel da aplicação; V-09).

**Alternativas consideradas:**
- Manter auditoria na Fase 7 (conforme `SECURITY_DESIGN.md` §4 e TASK-038): rejeitado por deixar o MVP sem registro de ações sensíveis.

## Decisão D-3 — Rate limiting antecipado para a Fase 2

**Decisão:** Rate limiting aplicado em `/auth/login` já na Fase 2.

**Rationale:** Endpoint de login é alvo direto de ataques de força bruta; protegê-lo desde o início reduz risco imediato.

**Consequências:**
- `SECURITY_DESIGN.md` §1.2 passa a refletir rate limiting na Fase 2/MVP.
- `IMPLEMENTATION_ROADMAP.md` Fase 2 passa a incluir rate limiting (antes só na Fase 7).
- Nova dependência (ex: `slowapi`) não listada em `backend/requirements.txt` (V-010); será adicionada na execução da subtarefa correspondente.

**Alternativas consideradas:**
- Manter rate limiting só na Fase 7 (conforme TASK-034): rejeitado por expor o login a força bruta durante o MVP.

## Decisão D-4 — Escopo por projeto na Fase 3

**Decisão:** IAM-07 (RBAC global) na Fase 2; IAM-08 (escopo por projeto) na Fase 3, dependente de TASK-011.

**Rationale:** RBAC global (`users.role`) é pré-requisito para escopo por projeto (`project_members.role`). TASK-011 cria as tabelas de projetos e membros; só depois faz sentido aplicar autorização por projeto.

**Consequências:**
- Até IAM-08 existir, rotas de projeto/suíte/caso/execução correm risco de IDOR se criadas antes da camada de escopo.
- Requisito de transição (D-B aprovado): enquanto IAM-08 não existir, todas as rotas de projeto/suíte/caso/execução devem ser protegidas por `require_project_access` ou, na impossibilidade de aplicar filtro no nível da query, restritas a admin global. Mitigação temporária até IAM-08.

**Alternativas consideradas:**
- IAM-08 na Fase 2: rejeitado porque depende de TASK-011 (tabelas de projeto) que pertencem à Fase 3.

## Decisão D-5 — execution:trigger_destructive apenas admin no MVP

**Decisão:** Execução de suíte destrutiva (`destructive=true`) restrita a usuários com `role=admin` global no MVP.

**Rationale:** Reduz superfície de risco de alteração acidental ou maliciosa de dados do alvo.

**Consequências:**
- Gerentes e visualizadores não podem disparar execuções destrutivas no MVP.
- Confirmação no frontend (`SECURITY_DESIGN.md` §2.3) ainda recomendada como UX.

**Alternativas consideradas:**
- Permitir manager também: rejeitado por ampliar demais o privilégio destrutivo no MVP.

## Decisão D-6 — ADR para o assessment, preservando numeração histórica do TASKS.md

**Decisão:** Registrar o assessment IAM como ADR-001; preservar a numeração histórica do `TASKS.md` (TASK-004 continua sendo `.env.example`; não reescrever nem renumerar `TASKS.md`).

**Rationale:** O `TASKS.md` é o backlog oficial da Nemotron; alterar sua numeração ou colunas violaria o princípio de preservação histórica.

**Consequências:**
- A decomposição IAM-00..IAM-12 + FE-01..FE-03 fica documentada no ADR-002 (tabela de rastreabilidade abaixo), não no `TASKS.md`.
- `PROJECT_CONTEXT.md` não é alterado (conforme relatório de validação).

**Alternativas consideradas:**
- Reestruturar `TASKS.md` com colunas "arquivos previstos" e "dependências": rejeitado por D-6.

## Decisão D-7 — Remoção de portas 5432/6379 do host como tarefa separada de infra

**Decisão:** Remover a publicação de 5432/6379 no host do `docker-compose.yml` como tarefa de infraestrutura separada (não parte desta execução de ADRs).

**Rationale:** Hardening de infra; evita exposição desnecessária de banco e fila à rede do host.

**Consequências:**
- Ferramentas do host (psql local, DBeaver) que esperem `localhost:5432` deixarão de funcionar sem ajuste de rede.
- A aplicação continua funcionando (containers se comunicam por rede interna via nomes `postgres`/`redis`).
- `.env.example` ainda declara `POSTGRES_HOST=localhost` e `DATABASE_URL` com `localhost` — inconsistência pré-existing que fica mais visível após a remoção.

**Alternativas consideradas:**
- Manter portas expostas no host: rejeitado por princípio de superfície mínima de exposição.

## Requisito de transição (D-B aprovado)

Enquanto IAM-08 (escopo por projeto) não existir, todas as rotas de projeto/suíte/caso/execução devem ser protegidas por `require_project_access` ou, na impossibilidade de aplicar filtro no nível da query, restritas a admin global. Esta é uma **mitigação temporária contra IDOR** até IAM-08 entrar em operação.

## Tabela de rastreabilidade — Fase 2 (IAM)

Mapeamento entre TASK oficiais (TASK-005 a TASK-010) e subtarefas IAM-00 a IAM-12 + FE-01 a FE-03.

| TASK oficial | Subtarefa | Objetivo | Arquivos previstos | Dependências |
|---|---|---|---|---|
| TASK-005 | IAM-00 | Fundação de persistência e configuração (SQLAlchemy async + asyncpg + Alembic + Pydantic-Settings) | `backend/app/core/config.py`, `backend/app/core/database.py`, `backend/app/models/base.py`, `backend/alembic/...`, `backend/pyproject.toml` | Fase 1 |
| TASK-005 | IAM-01 | Modelo de usuários e sessões (`users` + `refresh_tokens`) | `backend/app/models/user.py`, `backend/app/models/session.py`, `backend/app/models/__init__.py`, `backend/alembic/versions/0002_users_and_refresh_tokens.py` | IAM-00 |
| TASK-006 | IAM-02 | Hash de senha com bcrypt (fator ≥ 12) | `backend/app/core/security/password.py` | IAM-01 |
| TASK-006 | IAM-03 | Bootstrap do primeiro admin (seed/CLI) | `backend/app/core/bootstrap.py` (ou script de seed) | IAM-01, D-1 |
| TASK-007 | IAM-04 | Emissão de access + refresh tokens no login | `backend/app/core/security/tokens.py` | IAM-01, IAM-02 |
| TASK-007 | IAM-05 | Rate limiting em `/auth/login` | `backend/app/middleware/rate_limit.py` | D-3, nova dependência |
| TASK-008 | IAM-06 | Middleware/Dependency de autenticação (JWT + `token_version`) | `backend/app/core/security/auth.py` | IAM-01, IAM-04 |
| TASK-009 | IAM-07 | RBAC global (admin/manager/viewer) | `backend/app/core/security/rbac.py` | IAM-06 |
| TASK-010 | IAM-08 | Escopo por projeto (`project_members.role`) | `backend/app/core/security/project_access.py` | TASK-011, IAM-07, D-4 |
| (nova) | IAM-09 | Rotação e revogação de refresh tokens | `backend/app/core/security/refresh.py` | IAM-01, IAM-04 |
| (nova) | IAM-10 | Logout e revogação de sessão | `backend/app/api/auth.py` (endpoint `/auth/logout`) | IAM-01, IAM-09 |
| (nova) | IAM-11 | Tabela `audit_log` + service | `backend/app/models/audit.py`, `backend/app/services/audit.py` | D-2, V-09 |
| (nova) | IAM-12 | CSRF para refresh via cookie | `backend/app/middleware/csrf.py` | V-06 |
| (nova) | FE-01 | Scaffold do frontend React + TypeScript + Vite + Tailwind | `frontend/` (SPA completa) | Fase 6 |
| (nova) | FE-02 | Telas de login, cadastro e perfil | `frontend/src/pages/auth/...` | FE-01 |
| (nova) | FE-03 | Dashboard de projetos e execuções | `frontend/src/pages/projects/...`, `frontend/src/pages/executions/...` | FE-01, Fases 3-5 |
