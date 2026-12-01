# ADR-001 — IAM Architecture Assessment

**Status:** aceito — validado por Nemotron  
**Data:** 2026-11-24  
**Autor original:** usuário/GPT  
**Validador:** Nemotron (relatório de validação de 2026-11-24)

## Contexto

A Fase 1 (TASK-001 a TASK-004) e as subtarefas IAM-00 e IAM-01 já foram executadas no worktree `sentinel-minimax` (branch `ai/minimax`, commit `dd213bb`). O assessment técnico da arquitetura IAM (TASK-004) foi produzido fora do `TASKS.md`, propondo:

- Decomposição IAM-00 a IAM-12 + FE-01 a FE-03 para a Fase 2.
- Modelo JWT híbrido (access token stateless + refresh token opaco com rotação e revogação em banco).
- RBAC em dois níveis (global `users.role` + `project_members.role` por projeto).
- Tabela `audit_log` append-only.
- Decisões pendentes D-1 a D-7 (registro público, auditoria antecipada, rate limiting antecipado, escopo por projeto na Fase 2 ou 3, `execution:trigger_destructive`, numeração da TASK-004, remoção de portas do host no `docker-compose.yml`).

As decisões D-1 a D-7 foram aprovadas pelo usuário e estão formalizadas no ADR-002.

## Validação contra os 7 documentos

O assessment foi validado contra `ARCHITECTURE.md`, `SECURITY_DESIGN.md`, `DATA_MODEL.md`, `MODULES.md`, `IMPLEMENTATION_ROADMAP.md`, `TASKS.md` e `PROJECT_CONTEXT.md`. Conclusão: **não há conflitos rígidos com a stack oficial** (Python/FastAPI, PostgreSQL único, Redis+Celery, monólito modular, JWT+bcrypt, ausência de IA) nem com decisões já registradas.

Desvios intencionais e aprovados (documentados no ADR-002):

| Desvio | Onde está hoje | O que o assessment propõe |
|---|---|---|
| D-2: auditoria antecipada | `SECURITY_DESIGN.md` §4: log de auditoria imutável = **Futuro**; TASK-038 (Fase 7) | Tabela `audit_log` + service já na Fase 2 |
| D-3: rate limiting antecipado | TASK-034 (Fase 7); `SECURITY_DESIGN.md` §1.2 já exige rate limiting no MVP | Rate limiting em `/auth/login` já na Fase 2 |
| Refresh token obrigatório | `SECURITY_DESIGN.md` §1.1: refresh token **opcional** | Obrigatório, com rotação e revogação em banco |
| RBAC dois níveis | `DATA_MODEL.md` já tem `users.role` e `project_members.role` | Dois níveis explicitados (não é desvio de dados, apenas de escopo explícito) |

## Gaps identificados (V-01 a V-13)

V-01: Tabela `refresh_tokens` não está no `DATA_MODEL.md` (implementada em IAM-01 no worktree `sentinel-minimax`).  
V-02: Coluna `users.token_version` não está no `DATA_MODEL.md` (implementada em IAM-01).  
V-03: Tabela `audit_log` não está no `DATA_MODEL.md` (proposta, Fase 2, ainda não implementada).  
V-04: `POST /auth/refresh` não está nas interfaces do módulo IAM em `MODULES.md` §1.  
V-05: `API_INTERNAL_KEY` declarado em `.env.example` sem propósito definido.  
V-06: CSRF para refresh token via cookie não especificado (SameSite + header customizado ou token duplo).  
V-07: Frontend ainda não existe como SPA (apenas `index.html` estático no `sentinel-minimax`); FE-01 a FE-03 pressupõem esse scaffold (gap prévio, Fase 6).  
V-08: Se `AUTH_ALLOW_REGISTRATION=false` (D-1), nunca há "primeiro usuário vira admin" automático — necessário bootstrap via seed/CLI.  
V-09: `audit_log` append-only exige restrição de SQL no banco (`GRANT INSERT, SELECT` sem `UPDATE/DELETE` para o papel da aplicação).  
V-010: `slowapi` (ou similar) seria nova dependência não listada em `backend/requirements.txt`.  
V-011: Até IAM-08 (escopo por projeto), rotas de projeto/suíte/caso/execução correm risco de IDOR se criadas antes da camada de escopo.  
V-012: `execution:trigger_destructive` apenas admin (D-5) reduz superfície de risco, mas pode engessar fluxos de gerente em testes.  
V-013: Remoção de portas 5432/6379 do host (D-7) afeta ferramentas do host (psql local, DBeaver) que esperem `localhost:5432`.

## Modelo JWT híbrido

- **Access token:** JWT HS256, stateless, curta duração (15 min). Não revogável individualmente sem `token_version`.
- **Refresh token:** token opaco (não é JWT), hash SHA-256 armazenado em banco (`refresh_tokens.token_hash`), com rotação e revogação.
- **Revogação de sessão:** `users.token_version` incrementada invalida todos os access tokens emitidos antes da mudança (o JWT carrega a versão; comparação no middleware de autenticação).
- **Rotação de refresh:** a cada uso, o refresh token atual é revogado e um novo é emitido (mesmo `family_id`).
- **Revocação em banco:** `refresh_tokens.revoked_at` preenchido para revogar sessão específica.

## RBAC em dois níveis

- **Nível global:** `users.role` ∈ {`admin`, `manager`, `viewer`} — controle de acesso à plataforma.
- **Nível por projeto:** `project_members.role` ∈ {`admin`, `manager`, `viewer`} — controle de acesso dentro de um projeto específico (IAM-08, Fase 3, dependente de TASK-011).

## Tabela audit_log

Tabela append-only para registrar quem executou o quê. Conforme D-2, antecipada para a Fase 2. Exige restrição de banco para imutabilidade (V-09).

## Decisões D-1 a D-7

Detalhadas no ADR-002 (status: aceito).

## Notas técnicas emergidas na execução (2026-12-01)

- **Hash dummy (bcrypt):** o literal proposto na spec original era inválido (bcrypt rejeita salt malformado). A implementação usa `gensalt`+`hashpw` no import, com custo real de produção (`BCRYPT_ROUNDS=12`). O status do ADR-001 permanece "aceito — validado por Nemotron".

## Referências

- `ARCHITECTURE.md` — DEC-12 (JWT stateless), stack tecnológica.
- `SECURITY_DESIGN.md` — §1.1 (autenticação/autorização), §1.2 (rate limiting, CORS), §4 (MVP vs futuro).
- `DATA_MODEL.md` — tabela `users`, `project_members`, DDL proposto.
- `MODULES.md` — §1 (módulo IAM), interfaces FastAPI.
- `IMPLEMENTATION_ROADMAP.md` — Fase 2 (Identidade e Acesso), Fase 7 (Segurança e Hardening).
- `TASKS.md` — TASK-004 a TASK-010 (número histórico preservado, conforme D-6).
- `PROJECT_CONTEXT.md` — princípios (segurança por design, MVP demonstrável, sem IA).
