# Architecture Decision Records — Sentinel QA

Índice dos ADRs do projeto. Cada ADR documenta uma decisão arquitetural significativa, seu contexto, rationale, consequências e alternativas consideradas.

| Número | Título | Status | Data | Link |
|---|---|---|---|---|
| ADR-001 | IAM Architecture Assessment | proposto — validado por Nemotron | 2026-11-24 | [ADR-001-iam-architecture-assessment.md](./ADR-001-iam-architecture-assessment.md) |
| ADR-002 | Decisões de implementação IAM Fase 2 | aceito | 2026-11-24 | [ADR-002-phase-2-iam-decisions.md](./ADR-002-phase-2-iam-decisions.md) |
| ADR-003 | Fronteira do escopo do MVP | aceito | 2026-11-24 | [ADR-003-mvp-scope-boundary.md](./ADR-003-mvp-scope-boundary.md) |

## Como adicionar um novo ADR

1. Crie um arquivo `docs/adr/ADR-NNN-<slug>-kebab-case.md`.
2. Use o formato: Título, Status (`proposto` / `aceito` / `obsoleto` / `supersedido`), Data, Contexto, Decisão, Consequências, Alternativas consideradas, Referências.
3. Adicione uma linha à tabela acima.
4. Se um ADR anterior for substituído, marque-o como `supersedido` e aponte para o novo.
