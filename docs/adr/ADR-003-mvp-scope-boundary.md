# ADR-003 — Fronteira do escopo do MVP

**Status:** aceito  
**Data:** 2026-11-24

## Contexto

O MVP do Sentinel QA deve ser demonstrável para stakeholders. Este ADR define explicitamente o que está dentro e fora do escopo do MVP, servindo de guardrail contra escopo creep. As decisões D-C (usuário) definem: laboratório vulnerável próprio **dentro** do MVP; integrações CI/CD nativas e execução distribuída **fora**.

## Dentro do MVP

| Item | Descrição | Justificativa da inclusão |
|---|---|---|
| Fluxo end-to-end | Projeto → configuração de alvo autorizado → suíte → execução → resultado → relatório com evidências → comparação entre execuções (regression) | É o valor central do produto; necessário para demonstração (PROJECT_CONTEXT, princípio "MVP demonstrável") |
| Scores separados | QA, segurança, performance, acessibilidade, com cobertura e limitações | Cada motor de teste produz seu próprio score; relativiza o resultado geral |
| Laboratório vulnerável próprio | Aplicações propositalmente vulneráveis rodando junto ao Sentinel QA, para demonstrar detecção → correção → reteste | Permite demonstração fechada do ciclo detecção-correção sem depender de alvos externos (D-C aprovado) |
| IAM completo | Conforme ADR-001/ADR-002 (usuários, JWT híbrido, refresh, RBAC global, auditoria mínima, rate limiting em login) | Segurança por design é princípio do projeto (PROJECT_CONTEXT) |
| Um worker Celery | Execução single-worker (nó único) | Simplifica operação do MVP; cluster é pós-MVP (PROJECT_CONTEXT, fora de escopo) |

## Fora do MVP (roadmap futuro)

| Item | Descrição | Justificativa da exclusão |
|---|---|---|
| Integrações CI/CD nativas | GitHub Actions, GitLab CI, Jenkins | O `run-ci.ps1` já serve como demonstração de CI; integração nativa é pós-MVP (PROJECT_CONTEXT, fora de escopo) (D-C aprovado) |
| Execução distribuída | Múltiplos workers, cluster de nós de teste | Nó único para MVP; complexidade de rede e orquestração desnecessária (PROJECT_CONTEXT, fora de escopo) (D-C aprovado) |
| Plugins externos | Extensibilidade via plugins de terceiros | Não é necessário para o fluxo E2E demonstrável |
| Multi-tenancy real | Isolamento completo entre organizações/clientes | O modelo `projects` + `project_members` já oferece separação lógica suficiente para o MVP |
| Business logic testing | Testes de regras de negócio específicas do alvo | Fora do escopo de scanning automatizado genérico |
| Notificações e webhooks | Alertas por e-mail, Slack, webhooks | Não bloqueia o fluxo E2E principal |

## Decisão sobre laboratório vulnerável

O laboratório vulnerável próprio está **dentro** do MVP (D-C aprovado). Ele executa propositalmente vulneráveis (ex: OWASP Juice Shop, DVWA ou similar) rodando junto ao Sentinel QA, permitindo que o usuário:
1. Rode um scan de segurança contra o laboratório;
2. Veja vulnerabilidades detectadas;
3. Corrija o laboratório;
4. Reexecute o scan e compare resultados (regression).

Este ciclo fechado é o principal argumento de demonstração do MVP.
