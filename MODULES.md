# MODULES.md — Sentinel QA

Este documento define os módulos do Sentinel QA, suas responsabilidades, limites e interfaces. Cada módulo é coeso, tem responsabilidade única e comunica-se com outros módulos por contratos bem definidos. O backend é implementado em Python + FastAPI.

## 1. Módulo de Identidade e Acesso (IAM)

**Responsabilidades:**
- Cadastro, autenticação e gerenciamento de usuários.
- Controle de acesso baseado em papel (RBAC): admin, manager, viewer.
- Emissão e validação de tokens JWT.
- Gerenciamento de sessões e revogação de tokens.

**Limites:**
- Não conhece detalhes de execução de testes.
- Não armazena credenciais de aplicações alvo (apenas credenciais de usuários da plataforma).
- Não executa motores de teste.

**Arquivos implementados (IAM):**
- `backend/app/api/v1/auth.py` (`POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`)
- `backend/app/api/v1/users.py` (`GET /users`, `GET /users/me`, `GET /users/{id}`, `POST /users`, `PATCH /users/{id}`, `DELETE /users/{id}`)
- `backend/app/api/v1/projects.py` (`GET /projects`, `GET /projects/{id}`)
- `backend/app/api/v1/admin/audit.py` (`GET /admin/audit`)
- `backend/app/api/deps.py` (`get_current_user`, `require_roles`, `require_permission`, `require_project_access`, `has_project_access`)
- `backend/app/core/security/permissions.py` (catálogo RBAC global: 9 permissões)
- `backend/app/core/security/jwt.py`, `backend/app/core/security/tokens.py`, `backend/app/core/security/password.py`
- `backend/app/core/rate_limit.py` (limiter slowapi compartilhado)
- `backend/app/middleware/security.py` (security headers + CORS helper)
- `backend/app/services/auth.py`, `backend/app/services/users.py`, `backend/app/services/audit.py`
- `backend/app/models/user.py`, `backend/app/models/session.py`, `backend/app/models/project.py`, `backend/app/models/membership.py`, `backend/app/models/audit.py`

**Implementado em IAM-08 (commit `e30b268`):** `require_project_access` em `api/deps.py`, com bypass de admin (auditado via `access.bypass`) e 404 anti-enumeração para não-membros e projetos inexistentes.

## 2. Módulo de Projetos

**Responsabilidades:**
- CRUD de projetos.
- Associação de projetos a usuários (proprietário, membros).
- Definição da aplicação web alvo (URL base, ambiente).
- Metadata do projeto (nome, descrição, tags).

**Limites:**
- Não contém lógica de execução de testes.
- Não armazena scripts de teste (apenas referências a suítes).

**Interfaces (FastAPI):**
- `GET /projects`
- `POST /projects`
- `GET /projects/:id`
- `PUT /projects/:id`
- `DELETE /projects/:id`
- `GET /projects/:id/suites`

## 3. Módulo de Suítes de Teste

**Responsabilidades:**
- CRUD de suítes de teste dentro de um projeto.
- Classificação de suíte: funcional (Playwright) ou segurança (ZAP).
- Armazenamento de referência ao script ou configuração do teste.
- Vinculação de suíte a requisitos (rastreabilidade).
- Campo `destructive` para indicar se a suíte pode alterar dados do alvo.

**Limites:**
- Não executa testes.
- Não interpreta resultados de execução.

**Interfaces (FastAPI):**
- `GET /projects/:projectId/suites`
- `POST /projects/:projectId/suites`
- `GET /suites/:id`
- `PUT /suites/:id`
- `DELETE /suites/:id`
- `GET /suites/:id/cases`

## 4. Módulo de Casos de Teste

**Responsabilidades:**
- CRUD de casos de teste dentro de uma suíte.
- Definição de passos, entrada, resultado esperado e tipo (funcional/segurança).
- Vinculação a requisitos (rastreabilidade bidirecional).

**Limites:**
- Não executa o caso individualmente fora de uma suíte.
- Não armazena evidências (apenas referência).

**Interfaces (FastAPI):**
- `GET /suites/:suiteId/cases`
- `POST /suites/:suiteId/cases`
- `GET /cases/:id`
- `PUT /cases/:id`
- `DELETE /cases/:id`

## 5. Módulo de Execução

**Responsabilidades:**
- Criação de execuções (instância de corrida de uma suíte).
- Enfileiramento de tasks Celery para worker de execução.
- Consulta de status de execução (pendente, em execução, concluída, falhou).
- Cancelamento de execuções em andamento (best effort).

**Limites:**
- Não roda o motor de teste diretamente (delega ao worker Celery).
- Não armazena evidências (apenas caminhos).

**Interfaces (FastAPI):**
- `POST /executions` (submissão)
- `GET /executions`
- `GET /executions/:id`
- `GET /executions/:id/results`
- `POST /executions/:id/cancel`

## 6. Módulo de Motor de Execução (Worker Celery)

**Responsabilidades:**
- Consumo de tasks da fila Celery/Redis.
- Disparo do Playwright (funcional), OWASP ZAP (segurança), axe-core (acessibilidade) e Lighthouse (desempenho) via CLI.
- Controle de timeout, isolamento e variáveis de ambiente do processo.
- Captura de saída padrão, erro e código de saída.
- Armazenamento de evidências (screenshots, vídeos, logs, relatórios).
- Atualização de resultados no PostgreSQL.

**Limites:**
- Não expõe API HTTP externa.
- Não acessa diretamente o frontend.
- Não modifica suítes ou casos de teste (apenas lê para execução).

**Interfaces internas (Python/Celery):**
- `consume_task(task: ExecutionTask)`
- `run_playwright_suite(config: PlaywrightConfig): ExecutionResult`
- `run_zap_scan(config: ZapConfig): ExecutionResult`
- `run_axe_core(config: AxeConfig): ExecutionResult`
- `run_lighthouse(config: LighthouseConfig): ExecutionResult`
- `store_evidence(execution_id, artifact): artifact_url`

## 7. Módulo de Resultados e Relatórios

**Responsabilidades:**
- Armazenamento de resultados por caso de teste dentro de uma execução.
- Agregação de estatísticas (passou, falhou, erro, ignorado).
- Geração de relatório consolidado por execução.
- Rastreabilidade: requisito → caso → execução → resultado → evidência.

**Limites:**
- Não gera casos de teste automaticamente.
- Não executa testes.

**Interfaces (FastAPI):**
- `GET /executions/:id/results`
- `GET /executions/:id/report`
- `GET /projects/:id/reports` (agregado)
- `GET /results/:id/evidence/:artifact_name` (download)

## 8. Módulo de Armazenamento de Evidências

**Responsabilidades:**
- Armazenamento de arquivos binários gerados durante execuções.
- Controle de retenção e exclusão de artefatos antigos.
- Geração de URLs temporárias para download (se aplicável).

**Limites:**
- Não processa conteúdo dos arquivos.
- Não exibe arquivos diretamente no frontend (apenas download).

**Interfaces internas (Python):**
- `store(execution_id, type, stream): artifact_url`
- `retrieve(artifact_url): stream`
- `delete(artifact_url): void`

## 9. Rastreabilidade entre módulos

```
Requisito (PROJ-001)
   └─→ Caso de Teste (TC-001) ──→ Execução (EXE-001) ──→ Resultado (passou/falhou)
                                                      └─→ Evidência (screenshot_01.png)
```

Cada execução carrega o `suite_id`, que carrega o `project_id`, que carrega os requisitos vinculados. Isso permite navegar de qualquer evidência de volta ao requisito original.

## 10. Diferença entre MVP e futuro

| Módulo | MVP | Futuro |
|---|---|---|
| IAM | JWT, RBAC básico | OAuth2, SSO, MFA, auditoria detalhada |
| Projetos | CRUD simples | Clonagem de projetos, templates |
| Suítes | Referência a script + campo `destructive` | Editor visual, gravação codeless |
| Casos | CRUD manual | Importação de casos de ferramentas externas |
| Execução | Fila Celery + Redis, nó único | Cluster de workers, agendamento cron |
| Resultados | Relatório básico | Relatórios agendados, exportação PDF |
| Motor de Execução (Worker) | Playwright, ZAP, axe-core, Lighthouse | Mais motores, execução distribuída |
| Evidências | FS local | MinIO/S3, expiração automática |

---