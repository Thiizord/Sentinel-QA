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

Mapeamento entre TASK oficiais (`TASKS.md`, TASK-005 a TASK-010) e subtarefas IAM (conforme `ADR-001`), com status real da execução.

| TASK oficial | Subtarefa IAM | Descrição | Status real | Commit (sentinel-minimax) | Desvio / nota |
|---|---|---|---|---|---|
| — | IAM-00 | Persistência (SQLAlchemy async + asyncpg + Alembic + Pydantic-Settings) | feito | `dd213bb` | Tarefa técnica sem TASK oficial |
| TASK-005 | IAM-01 | Modelo de usuários e sessões (`users` + `refresh_tokens`) | feito | `9b99b9d` | — |
| TASK-010 | IAM-02 | Senha armazenada como hash bcrypt (nunca texto plano) | feito | `83a40d1` | Hash dummy gerado via `gensalt`+`hashpw` no import (literal da spec inválido) |
| — | IAM-03 | Bootstrap do primeiro admin (seed/CLI) | feito | `075827a` | Tarefa nova (★), sem TASK oficial |
| TASK-006 | IAM-04 | Endpoint `POST /auth/register` (cadastra usuário e retorna JWT) | feito | `c027632` | — |
| TASK-007 | IAM-05 | Endpoint `POST /auth/login` (JWT access + refresh com rotação, rate limiting) | feito | `6a3fe96` | Executada como tarefa única (não dividida) |
| TASK-008 | IAM-06 | Dependency `get_current_user` + claim `tv` + `GET /auth/me` | feito | `0610c81` | `GET /auth/me` adicionado (não previsto no ADR-002); validação `tv` antes do DB para evitar 500 com `sub` não-UUID |
| TASK-009 | IAM-07 | RBAC global (`require_roles`, `require_permission`) + `GET /users` (admin) | feito | `4622e79` | `GET /users` adicionado (antecipa parte do IAM-11) |
| TASK-011 (Fase 3) | IAM-08 | `require_project_access` (escopo por projeto) | feito | `e30b268` | Implementado sobre o esqueleto de TASK-011 (opção (d) híbrida); 404 anti-enumeração; bypass de admin auditado |
| — | IAM-10 | Auditoria de eventos | feito | `ca14012` | Tabela append-only com triggers BEFORE UPDATE/DELETE; 6 eventos integrados; GET /admin/audit |
| — | IAM-11 | `GET /users/me` + CRUD de usuários | feito | `4509178` | Soft delete (is_active=false + token_version++); auditoria de 4 eventos; último admin protegido |
| — | IAM-12 | CORS + security headers | feito | `47aa134` | 5 headers em todas as respostas; HSTS condicional; CORS com validação de "*" no startup |

### Notas técnicas adicionais emergidas na execução (2026-12-02)

- **Middleware de segurança (IAM-12):** SecurityHeadersMiddleware é o middleware mais externo (adicionado por último no main.py), garantindo que os 5 headers apareçam inclusive em respostas de preflight CORS e erros 4xx/5xx.
- **Soft delete de usuário (IAM-11):** DELETE /users/{id} marca is_active=False e incrementa token_version, invalidando access tokens em massa. Coerente com ON DELETE RESTRICT em audit_log.actor_user_id.
- **Anti-enumeração (IAM-08):** projeto inexistente e projeto sem acesso retornam o mesmo 404, para não revelar a existência de recursos.
| FE-01 | — | Scaffold do frontend React + TypeScript + Vite + Tailwind | pendente | — | Fase 6 |
| FE-02 | — | Telas de login, cadastro e perfil; migração do refresh token para cookie `httpOnly` | pendente | — | Transporte do refresh token hoje via body |
| FE-03 | — | Dashboard de projetos e execuções | pendente | — | Fase 6 |

### Notas técnicas emergidas na execução (2026-12-01)

- **Hash dummy (bcrypt):** o literal proposto na spec original era inválido (bcrypt rejeita salt malformado). A implementação usa `gensalt`+`hashpw` no import, com custo real de produção (`BCRYPT_ROUNDS=12`). Ver `ADR-001`.
- **Ordem de validação do `get_current_user`:** a checagem de `tv` ocorre antes da consulta ao banco para evitar HTTP 500 com `sub` não-UUID.
- **Transporte do refresh token:** no MVP sem frontend React, o refresh token viaja no body das requisições `/auth/login`, `/auth/refresh` e `/auth/logout`. A migração para cookie `httpOnly` fica em FE-02.

### IAM-09 (removido dos pendentes)

IAM-09 (rotação e revogação de refresh tokens, logout e detecção de reuso) foi absorvido pelo IAM-05 por decisão do usuário em 2026-11-25. Não é mais uma subtarefa pendente.

### Ordem IAM-08 vs TASK-011

Opção (d) híbrida aprovada em 2026-12-01: esqueleto mínimo de TASK-011 (`projects` + `project_members` + migração + seed) será antecipado para a Fase 2 como pré-requisito do IAM-08. IAM-08 (`require_project_access`) será então implementado sobre dados reais. A lógica de negócio completa de TASK-011 permanece na Fase 3.
