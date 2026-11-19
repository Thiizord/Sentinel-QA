# TASKS.md — Sentinel QA

Este documento lista tarefas pequenas, independentes e verificáveis para implementação posterior. Cada tarefa possui critério de aceite e sugestão de teste. Nenhuma tarefa envolve implementação de código neste momento.

Formato: `TASK-XXX | Nome | Fase | Critério de Aceite | Sugestão de Teste | MVP/Futuro`

## Fase 1 — Fundação

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-001 | Estrutura de pastas criada (backend, frontend, worker, docker, docs) | `ls` confirma existência dos diretórios | MVP |
| TASK-002 | Docker Compose sobe backend (FastAPI), frontend, PostgreSQL, Redis e worker Celery sem erro | `docker compose up` executa e todos os containers ficam healthy | MVP |
| TASK-003 | CI básico rodando lint e build sem erro | Pipeline executa e termina com exit code 0 | MVP |
| TASK-004 | Variáveis de ambiente documentadas em `.env.example` | Arquivo existe com todas as variáveis necessárias | MVP |

## Fase 2 — Identidade e Acesso

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-005 | Tabela `users` criada no PostgreSQL via SQLAlchemy com colunas definidas | Query SQL retorna colunas esperadas | MVP |
| TASK-006 | Endpoint `POST /auth/register` cadastra usuário e retorna JWT | Requisição HTTP retorna 201 com token | MVP |
| TASK-007 | Endpoint `POST /auth/login` autentica e retorna JWT | Login com senha correta retorna 200 com token; senha errada retorna 401 | MVP |
| TASK-008 | Dependency de autenticação FastAPI rejeita rotas protegidas sem token | Requisição sem header Authorization retorna 401 | MVP |
| TASK-009 | RBAC: rota admin acessível apenas por role admin | Usuário viewer recebe 403 em rota admin | MVP |
| TASK-010 | Senha armazenada como hash bcrypt, nunca texto plano | Inspeção do banco não revela senha legível | MVP |

## Fase 3 — Projetos e Suítes

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-011 | Tabelas `projects`, `project_members`, `test_suites`, `test_cases` criadas via SQLAlchemy | Query SQL retorna colunas esperadas | MVP |
| TASK-012 | `POST /projects` cria projeto com URL de alvo validada (Pydantic) | Requisição com URL válida retorna 201; URL inválida (ex: file://) retorna 400 | MVP |
| TASK-013 | `POST /projects/:id/suites` cria suíte funcional ou de segurança | Requisição retorna 201 com tipo correto | MVP |
| TASK-014 | `POST /suites/:id/cases` cria caso de teste vinculado à suíte | Requisição retorna 201; caso listado na suíte | MVP |
| TASK-015 | Validação de URL de alvo bloqueia endereços internos (SSRF) | URL `http://169.254.169.254` retorna 400 | MVP |
| TASK-016 | Listar suítes de um projeto retorna apenas suítes desse projeto | Requisição `GET /projects/:id/suites` filtra corretamente | MVP |

## Fase 4 — Motor de Execução

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-017 | Tabela `executions` criada com status inicial `pending` | Inserção retorna status `pending` | MVP |
| TASK-018 | Celery com Redis aceita task de execução | Task enfileirada é consumida pelo worker | MVP |
| TASK-019 | Worker Celery dispara Playwright para suíte funcional | Execução de teste simples chega a `completed` ou `failed` | MVP |
| TASK-020 | Worker Celery dispara OWASP ZAP para suíte de segurança | Scan simples gera relatório e atualiza execução | MVP |
| TASK-021 | Timeout de execução encerra processo após limite | Execução com loop infinito é cancelada após X minutos | MVP |
| TASK-022 | Status da execução transita pendente → running → completed | Polling da API reflete transições de status | MVP |

## Fase 5 — Resultados e Evidências

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-023 | Tabela `execution_results` armazena resultado por caso | Após execução, cada caso tem linha com status | MVP |
| TASK-024 | Tabela `evidence` armazena caminho de arquivo local | Após execução, pelo menos um artefato está vinculado | MVP |
| TASK-025 | `GET /executions/:id/results` retorna resultados agregados | Requisição retorna JSON com totais (passou/falhou/erro) | MVP |
| TASK-026 | Download de evidência via API autenticada | Requisição com token retorna arquivo binário | MVP |
| TASK-027 | Relatório consolidado por execução | Endpoint retorna resumo de status por suíte | MVP |

## Fase 6 — Frontend MVP

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-028 | Tela de login e cadastro funcionando | Usuário se cadastra e faz login na UI | MVP |
| TASK-029 | Dashboard lista projetos do usuário | Usuário vê apenas seus projetos após login | MVP |
| TASK-030 | Criar e editar suíte via frontend | Formulário cria suíte e lista na tela | MVP |
| TASK-031 | Disparar execução via frontend | Botão de executar submete suíte e mostra status | MVP |
| TASK-032 | Visualizar resultados e baixar evidências | Tela exibe resultado e permite download de arquivo | MVP |

## Fase 7 — Segurança e Hardening

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-033 | SSRF: bloqueio de IPs privados e metadados de nuvem | Tentativa de scan em `169.254.169.254` é rejeitada | MVP |
| TASK-034 | Rate limiting ativo em endpoints de autenticação | Muitas requisições rápidas retornam 429 | MVP |
| TASK-035 | CORS restrito a origens configuradas | Requisição de origem não permitida é bloqueada | MVP |
| TASK-036 | Headers de segurança presentes | Resposta HTTP contém `X-Frame-Options`, `CSP`, etc. | MVP |
| TASK-037 | Logs não contêm senhas ou tokens | Inspeção de logs não revela secrets | MVP |
| TASK-038 | Auditoria: execuções registram `triggered_by` | Cada linha em `executions` tem usuário vinculado | MVP |
| TASK-039 | Restrição de escopo de execução (domínio do projeto) | Teste que tenta acessar domínio diferente do `target_url` do projeto é abortado | MVP |
| TASK-040 | Confirmação de testes destrutivos no frontend | Suíte com `destructive=true` só executa após checkbox de confirmação | MVP |
| TASK-041 | Isolamento de execução (task Celery separada) | Cada execução roda em task Celery isolada, sem acesso ao FS do host além do diretório de evidências | MVP |
| TASK-042 | Criptografia de credenciais de aplicações alvo | Credenciais armazenadas no banco são criptografadas (AES-256), nunca texto plano | MVP |

## Fase 8 — MVP Final

| Tarefa | Critério de Aceite | Sugestão de Teste | MVP/Futuro |
|---|---|---|---|
| TASK-043 | Teste end-to-end do fluxo completo (pytest + HTTPX) | Script automatizado percorre cadastro → projeto → suíte → execução → resultado | MVP |
| TASK-044 | Documentação de usuário básica | README do usuário existe e descreve fluxo principal | MVP |
| TASK-045 | Release candidato 1.0.0-MVP | Tag criada e build de produção funcionando | MVP |

## Rastreabilidade de tarefas para requisitos

| Requisito (PROJECT_CONTEXT) | Tarefas relacionadas |
|---|---|
| OBJ-01 (Projetos) | TASK-011, TASK-012, TASK-016 |
| OBJ-02 (Suítes) | TASK-013, TASK-014 |
| OBJ-03 (Execução) | TASK-017, TASK-018, TASK-019, TASK-020, TASK-021, TASK-022 |
| OBJ-04 (Dashboard) | TASK-028, TASK-029, TASK-031 |
| OBJ-05 (Rastreabilidade) | TASK-023, TASK-024, TASK-025, TASK-026, TASK-027, TASK-038 |
| OBJ-06 (Sem IA) | Todas (nenhuma tarefa inclui IA integrada) |

---