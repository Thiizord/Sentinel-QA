# ARCHITECTURE.md — Sentinel QA

## 1. Visão geral da arquitetura

O Sentinel QA adota uma **arquitetura monolítica modular** com separação clara entre camadas:

- **Frontend:** SPA (React + TypeScript + Vite + Tailwind CSS) consumindo a API REST.
- **Backend:** API REST (Python + FastAPI + Pydantic + SQLAlchemy) orquestrando módulos.
- **Banco de dados:** PostgreSQL como único banco de dados do MVP (usuários, projetos, suítes, execuções, resultados, evidências, fila de jobs).
- **Fila de execução assíncrona:** Redis + Celery para processamento de jobs de execução de testes.
- **Motores de execução:** Playwright (testes funcionais E2E), OWASP ZAP (scanning de segurança), axe-core e Lighthouse (acessibilidade e desempenho).
- **Armazenamento de evidências:** Sistema de arquivos local no MVP.
- **Containerização:** Docker e Docker Compose.

A comunicação entre frontend e backend é síncrona (REST/JSON). A comunicação entre backend e motores de execução é assíncrona via Celery/Redis.

## 2. Diagrama lógico de componentes (texto)

```
+----------------+      REST/JSON      +---------------------+
|   Frontend     | <==================> |   Backend (API)     |
| (React + TS    |                     | (Python + FastAPI)  |
|  + Vite +      |                     +----------+----------+
|   Tailwind)    |                            |
+----------------+                            |
                                                   | Celery/Redis (async)
                                                   v
+----------------+      processo/CLI      +---------------------+
|  Motor de      | <====================> |  Worker Celery      |
|  Execução      |      (Playwright/ZAP/  |  (orquestração)     |
|  (Playwright,  |       axe-core,        |                     |
|   ZAP, axe,    |        Lighthouse)     +----------+----------+
|   Lighthouse) |                            |
+----------------+                            v
                                             +---------------------+
                                             | Banco de Dados      |
                                             | PostgreSQL (único)  |
                                             +---------------------+
                                                    |
                                             +---------------------+
                                             | Armazenamento de    |
                                             | Evidências (FS local)|
                                             +---------------------+
```

## 3. Stack tecnológica oficial

| Camada | Tecnologia | Justificativa |
|---|---|---|
| Frontend | React + TypeScript + Vite + Tailwind CSS | SPA moderna, tipagem forte, build rápido, estilização utilitária, fácil de demonstrar |
| Backend | Python + FastAPI + Pydantic + SQLAlchemy | API assíncrona nativa, validação de dados com Pydantic, ORM maduro, ecossistema Python para automação e segurança |
| Banco de dados | PostgreSQL | Único banco do MVP, ACID, suporte a JSONB, amplamente adotado, fácil operação via Docker |
| Fila de jobs | Redis + Celery | Execução assíncrona de testes sem travar a UI, retry controlado, múltiplos workers, ecossistema Python maduro |
| Motor funcional | Playwright | Suporte a múltiplos navegadores, auto-wait, geração de evidências nativa, headless |
| Motor segurança | OWASP ZAP | Padrão aberto de scanning web, API de automação, relatórios estruturados |
| Acessibilidade | axe-core | Testes automatizados de acessibilidade web |
| Desempenho | Lighthouse | Auditoria de desempenho, boas práticas, SEO, PWA |
| Autenticação | JWT + bcrypt (via Python libs) | Simples, stateless, suficiente para MVP |
| Containerização | Docker + Docker Compose | Ambiente reproduzível, fácil demonstração e instalação |
| Armazenamento de evidências | Sistema de arquivos local | Baixa complexidade para MVP, caminho de arquivo armazenado no PostgreSQL |

## 4. Decisões arquiteturais e justificativas

### DEC-01: Monolito modular (não microsserviços)
**Decisão:** Iniciar com um monolito modular, separando módulos por fronteira lógica dentro de um único deploy.
**Justificativa:** MVP exige velocidade de desenvolvimento e simplicidade operacional. Microsserviços adicionariam complexidade de rede, deploy e observabilidade desnecessária nesta fase. A separação modular permite futura extração de serviços sem reescrever.

### DEC-02: Python + FastAPI como backend
**Decisão:** Utilizar Python com FastAPI como framework principal do backend.
**Justificativa:** FastAPI oferece suporte nativo a async/await, geração automática de documentação OpenAPI/Swagger, validação de request/response com Pydantic, e desempenho elevado. O ecossistema Python é amplamente utilizado em automação de testes (Playwright, pytest) e segurança (OWASP ZAP integração), facilitando a reutilização de bibliotecas.

### DEC-03: Pydantic para validação de dados
**Decisão:** Utilizar Pydantic para schemas de entrada e saída da API.
**Justificativa:** Garante tipagem forte e validação automática de dados de entrada, prevenção de ataques por dados malformados, e integração nativa com FastAPI.

### DEC-04: SQLAlchemy como ORM
**Decisão:** Utilizar SQLAlchemy para acesso ao banco de dados PostgreSQL.
**Justificativa:** ORM maduro e amplamente adotado no ecossistema Python, suporte a queries complexas, migrations via Alembic, e portabilidade entre bancos se necessário no futuro.

### DEC-05: PostgreSQL como único banco de dados
**Decisão:** Utilizar apenas PostgreSQL para todos os dados do MVP, incluindo metadados de execução e fila de jobs.
**Justificativa:** Simplifica operação, backup e provisionamento via Docker. Evita a complexidade de manter dois bancos (PostgreSQL + SQLite) em um MVP de nó único. Celery pode utilizar o próprio PostgreSQL como backend de resultados ou Redis como broker, ambos rodando no mesmo ambiente Docker.

### DEC-06: Redis + Celery para execução assíncrona
**Decisão:** Utilizar Redis como broker e Celery como worker para processamento assíncrono de testes.
**Justificativa:** Testes E2E (Playwright) e de segurança (ZAP) podem demorar minutos. Bloquear a thread HTTP prejudicaria a experiência do usuário. Celery permite múltiplos workers concorrentes, retry automático, e monitoramento de tarefas. É a solução padrão no ecossistema Python para filas de jobs.

### DEC-07: Playwright para testes funcionais E2E
**Decisão:** Utilizar Playwright como motor de automação funcional.
**Justificativa:** Suporta Chromium, Firefox e WebKit; possui auto-wait que reduz flakiness; gera screenshots e vídeos nativamente; roda em modo headless; possui boa documentação e comunidade ativa; integra bem com pytest e Python.

### DEC-08: OWASP ZAP para segurança web
**Decisão:** Integrar OWASP ZAP como motor de scanning de segurança.
**Justificativa:** É um padrão aberto da indústria, possui API de automação, gera relatórios estruturados (JSON/XML/HTML), e cobre vulnerabilidades comuns (XSS, SQL Injection, headers ausentes, etc.).

### DEC-09: axe-core e Lighthouse como complementos
**Decisão:** Integrar axe-core para acessibilidade e Lighthouse para desempenho como motores opcionais de análise.
**Justificativa:** Estendem o escopo de qualidade além de funcional e segurança, entregando relatórios de acessibilidade e desempenho sem complexidade adicional significativa.

### DEC-10: Produto sem IA integrada
**Decisão:** Nenhum componente de IA generativa fará parte do produto entregue.
**Justificativa:** Alinhado ao README.md. Nemotron e MiniMax são ferramentas de apoio ao desenvolvimento da equipe, não expostos aos usuários finais. Evita dependência de APIs externas, custos variáveis e preocupações de privacidade de dados de teste.

### DEC-11: Execução assíncrona via Celery
**Decisão:** Testes não rodam inline na requisição HTTP; são enfileirados via Celery/Redis e processados por worker separado.
**Justificativa:** Testes E2E e de segurança podem demorar minutos. A fila permite múltiplas execuções concorrentes, retry controlado, e não bloqueia a API.

### DEC-12: Autenticação JWT stateless
**Decisão:** Utilizar JWT para sessões de usuário, sem servidor de sessão centralizado.
**Justificativa:** Simplifica escalabilidade horizontal futura e elimina necessidade de armazenar sessões no backend. Adequado para MVP com um único nó.
**Nota:** Modelo híbrido: access token stateless (JWT HS256, 15 min) + refresh token opaco com rotação e revogação em banco. Ver ADR-001 e ADR-002.

## 5. Comunicação entre módulos

### Frontend ↔ Backend (REST/JSON)
- Protocolo: HTTPS (HTTP em desenvolvimento local).
- Formato: JSON.
- Autenticação: Header `Authorization: Bearer <JWT>`.
- Validação: Pydantic schemas em todos os endpoints.
- Erros: RFC 7807 (Problem Details) ou padrão próprio com `code`, `message`, `details`.

### Backend ↔ Worker (Celery/Redis)
- O backend enfileira um task Celery contendo: `suite_id`, `execution_id`, `target_url`, `test_type` (funcional|segurança|acessibilidade|desempenho), `config`.
- O worker consome a task, dispara o processo CLI do Playwright/ZAP/axe-core/Lighthouse com parâmetros, captura saída padrão e erro, e armazena artefatos.
- Comunicação de retorno: atualização direta no PostgreSQL (status da execução e resultados) + caminho das evidências no sistema de arquivos local.

### Backend ↔ Banco de Dados (PostgreSQL)
- Acesso via SQLAlchemy (ORM) ou queries SQL parametrizadas.
- Nunca SQL concatenado com entrada do usuário.

## 6. Contratos de comunicação (resumo)

| Contrato | Origem | Destino | Formato | Síncrono/Assíncrono |
|---|---|---|---|---|
| API Projetos | Frontend | Backend (FastAPI) | JSON/REST | Síncrono |
| API Suítes de Teste | Frontend | Backend (FastAPI) | JSON/REST | Síncrono |
| API Execuções | Frontend | Backend (FastAPI) | JSON/REST | Síncrono (submissão), assíncrono (resultado via polling) |
| Task de Execução | Backend | Worker (Celery/Redis) | JSON (task) | Assíncrono |
| Comando Motor | Worker | Playwright/ZAP/axe/Lighthouse | CLI/processo | Assíncrono |
| Gravação Resultado | Worker | PostgreSQL | SQLAlchemy/SQL | Síncrono (dentro do worker) |
| Armazenamento Evidência | Worker | FS local | Arquivo binário | Síncrono (dentro do worker) |

## 7. Diferença entre MVP e funcionalidades futuras

| Componente | MVP | Futuro (pós-MVP) |
|---|---|---|
| Autenticação | JWT simples, RBAC básico | OAuth2, SSO, MFA, auditoria de acesso avançada |
| Testes funcionais | Playwright, scripts manuais | Gravação de testes (codeless), exportação para código |
| Testes de segurança | ZAP scan básico, regras padrão | Scans avançados, API security, DAST configurável |
| Acessibilidade/Desempenho | axe-core, Lighthouse básicos | Relatórios detalhados, integração CI |
| Execução | Nó único, Celery + Redis | Cluster de workers, execução distribuída, auto-scaling |
| Evidências | Sistema de arquivos local | MinIO/S3, CDN, expiração automática de artefatos |
| Banco | PostgreSQL único | Particionamento, read replicas |
| Integração | API REST aberta | Webhooks, plugins CI/CD nativos |
| Relatórios | Dashboard básico | Relatórios agendados, exportação PDF/CSV, métricas de tendência |

---