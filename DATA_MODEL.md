# DATA_MODEL.md — Sentinel QA

**Importante:** Este DDL é uma **proposta documentada** apenas. Não executar migrations, não criar estruturas em banco de dados e não alterar nenhum esquema existente.

## 1. Visão geral

O modelo de dados é relacional, utilizando **PostgreSQL como único banco de dados do MVP**. Todas as tabelas possuem campos de auditoria (`created_at`, `updated_at`) e soft delete (`deleted_at`) quando aplicável. O campo `created_by` não é usado como coluna geral; a autoria de execuções é capturada via `triggered_by` na tabela `executions`.

## 2. Entidades principais

### Tabela: users
Armazena usuários da plataforma.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | Identificador único |
| email | VARCHAR(255) | NOT NULL UNIQUE | Email de login |
| password_hash | VARCHAR(255) | NOT NULL | Hash bcrypt da senha |
| name | VARCHAR(255) | NOT NULL | Nome completo |
| role | VARCHAR(50) | NOT NULL DEFAULT 'viewer' | admin, manager, viewer |
| is_active | BOOLEAN | NOT NULL DEFAULT true | Usuário ativo/inativo |
| token_version | INTEGER | NOT NULL DEFAULT 0 | Versão do token para revogação de sessão (incrementada a cada logout ou alteração de senha) |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | Data de criação |
| updated_at | TIMESTAMP | NOT NULL DEFAULT now() | Data de atualização |

### Tabela: refresh_tokens
Armazena sessões de refresh (token opaco, hash SHA-256). Implementado em IAM-01.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | Identificador único |
| user_id | UUID | NOT NULL FK → users.id | Usuário dono da sessão |
| token_hash | VARCHAR(64) | NOT NULL UNIQUE | Hash SHA-256 do token opaco (64 chars hex) |
| family_id | UUID | NOT NULL | Agrupa a cadeia de rotações do refresh token |
| expires_at | TIMESTAMP | NOT NULL | Data de expiração do token |
| revoked_at | TIMESTAMP | NULL | Data de revogação (nulo = ativo) |
| replaced_by_id | UUID | NULL FK → refresh_tokens.id | Token que substituiu este (rotação) |
| user_agent | TEXT | NULL | User-Agent do cliente na criação |
| ip_address | VARCHAR(45) | NULL | IPv4/IPv6 do cliente na criação |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | Data de criação |
| last_used_at | TIMESTAMP | NULL | Último uso do token |

### Tabela: audit_log
Log de auditoria append-only (quem executou o quê). Implementado em IAM-10 (commit `ca14012`), com triggers PostgreSQL `BEFORE UPDATE` e `BEFORE DELETE` que bloqueiam modificação em nível de linha. TRUNCATE continua permitido (não dispara row triggers) para viabilizar cleanup de teste.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | BIGSERIAL | NOT NULL PK | Identificador (autoincrement) |
| actor_user_id | UUID | NULL FK → users.id ON DELETE RESTRICT | Usuário que executou a ação (nulo se sistema/anônimo) |
| actor_role | VARCHAR(50) | NULL | Papel do ator no momento do evento |
| action | VARCHAR(100) | NOT NULL | Tipo de ação (ex: auth.login.success, user.deactivated) |
| result | VARCHAR(20) | NOT NULL | Desfecho (allowed, denied, error) |
| resource_type | VARCHAR(100) | NULL | Tipo do recurso afetado (user, project, etc.) |
| resource_id | UUID | NULL | ID do recurso afetado |
| project_id | UUID | NULL | ID do projeto relacionado (quando aplicável) |
| ip_address | VARCHAR(45) | NULL | IP de origem |
| user_agent | TEXT | NULL | User-Agent do cliente |
| detail | JSON | NULL | Contexto do evento (sem dados sensíveis) |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() | Data/hora do evento |

Índices: actor_user_id, action, project_id, created_at.

Triggers: `audit_log_no_update` (BEFORE UPDATE), `audit_log_no_delete` (BEFORE DELETE), ambos executando `prevent_audit_modification()` que levanta exceção PL/pgSQL.

Eventos registrados no MVP: `auth.login.success`, `auth.login.failed`, `auth.logout`, `auth.token.reuse_detected`, `access.denied`, `access.bypass`, `user.created`, `user.updated`, `user.role_changed`, `user.deactivated`.

### Tabela: projects
Projetos de teste, cada um vinculado a uma aplicação web alvo. Proposto para o esqueleto de TASK-011 (Fase 2, antecipação parcial).

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | Identificador único |
| name | VARCHAR(255) | NOT NULL | Nome do projeto |
| description | TEXT | NULL | Descrição |
| target_url | VARCHAR(2048) | NOT NULL | URL base da aplicação alvo (proposto para Fase 3; ainda não implementado). |
| owner_id | UUID | NOT NULL FK → users.id | Proprietário do projeto |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | |
| updated_at | TIMESTAMP | NOT NULL DEFAULT now() | |
| deleted_at | TIMESTAMP | NULL | Soft delete (proposto para Fase 3; ainda não implementado). |

### Tabela: project_members
Vincula usuários a projetos com papéis específicos no projeto. Proposto para o esqueleto de TASK-011 (Fase 2, antecipação parcial).

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | |
| project_id | UUID | NOT NULL FK → projects.id | |
| user_id | UUID | NOT NULL FK → users.id | |
| role | VARCHAR(20) | NOT NULL DEFAULT 'viewer' | Papel no projeto. CHECK: IN ('manager','viewer'). Admin global não é papel de projeto — usa bypass via require_project_access. |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | |

### Tabela: test_suites
Suítes de teste dentro de um projeto.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | |
| project_id | UUID | NOT NULL FK → projects.id | |
| name | VARCHAR(255) | NOT NULL | Nome da suíte |
| description | TEXT | NULL | |
| type | VARCHAR(50) | NOT NULL | 'functional', 'security', 'accessibility', 'performance' |
| script_reference | TEXT | NULL | Caminho/referência ao script de teste |
| config_json | JSONB | NULL | Configuração específica da suíte |
| destructive | BOOLEAN | NOT NULL DEFAULT false | Indica se a suíte pode alterar dados do alvo |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | |
| updated_at | TIMESTAMP | NOT NULL DEFAULT now() | |

### Tabela: test_cases
Casos de teste individuais dentro de uma suíte.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | |
| suite_id | UUID | NOT NULL FK → test_suites.id | |
| requirement_id | VARCHAR(100) | NULL | ID do requisito rastreável |
| name | VARCHAR(255) | NOT NULL | Nome do caso |
| steps | TEXT | NULL | Passos detalhados |
| expected_result | TEXT | NULL | Resultado esperado |
| type | VARCHAR(50) | NOT NULL | 'functional', 'security', 'accessibility', 'performance' |
| order_index | INTEGER | NOT NULL DEFAULT 0 | Ordem de execução |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | |

### Tabela: executions
Instância de corrida de uma suíte.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | |
| suite_id | UUID | NOT NULL FK → test_suites.id | |
| triggered_by | UUID | NOT NULL FK → users.id | Usuário que iniciou |
| status | VARCHAR(50) | NOT NULL DEFAULT 'pending' | pending, running, completed, failed, cancelled |
| started_at | TIMESTAMP | NULL | |
| completed_at | TIMESTAMP | NULL | |
| total_cases | INTEGER | NOT NULL DEFAULT 0 | |
| passed_cases | INTEGER | NOT NULL DEFAULT 0 | |
| failed_cases | INTEGER | NOT NULL DEFAULT 0 | |
| error_cases | INTEGER | NOT NULL DEFAULT 0 | |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | |

### Tabela: execution_results
Resultado de cada caso de teste dentro de uma execução.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | |
| execution_id | UUID | NOT NULL FK → executions.id | |
| test_case_id | UUID | NOT NULL FK → test_cases.id | |
| status | VARCHAR(50) | NOT NULL | passed, failed, error, skipped |
| error_message | TEXT | NULL | Mensagem de erro se falhou |
| duration_ms | INTEGER | NULL | Tempo de execução |
| executed_at | TIMESTAMP | NOT NULL DEFAULT now() | |

### Tabela: evidence
Evidências geradas durante execuções.

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| id | UUID | NOT NULL PK | |
| execution_id | UUID | NOT NULL FK → executions.id | |
| test_case_id | UUID | NULL FK → test_cases.id | |
| type | VARCHAR(50) | NOT NULL | screenshot, video, log, scan_report, accessibility_report, performance_report |
| file_path | VARCHAR(1024) | NOT NULL | Caminho no armazenamento local |
| file_size_bytes | BIGINT | NULL | |
| mime_type | VARCHAR(100) | NULL | |
| created_at | TIMESTAMP | NOT NULL DEFAULT now() | |

## 3. Relacionamentos

```
users 1:N projects (owner)
users 1:N project_members
projects 1:N project_members
projects 1:N test_suites
test_suites 1:N test_cases
test_suites 1:N executions
users 1:N executions (triggered_by)
executions 1:N execution_results
executions 1:N evidence
test_cases 1:N execution_results
test_cases 1:N evidence
```

## 4. Rastreabilidade de dados

A rastreabilidade é garantida por cadeia de chaves estrangeiras:
- **Requisito:** `test_cases.requirement_id` (texto, para flexibilidade de importar IDs externos).
- **Caso de teste:** `test_cases.id` vinculado a `test_suites.id`.
- **Execução:** `executions.suite_id` vinculado à suíte.
- **Resultado:** `execution_results.test_case_id` vinculado ao caso.
- **Evidência:** `evidence.execution_id` e opcionalmente `evidence.test_case_id`.

Consulta de rastreabilidade exemplo:
```sql
SELECT r.requirement_id, c.name AS case_name, e.status AS execution_status,
       r2.status AS result_status, ev.file_path AS evidence_path
FROM test_cases c
JOIN executions ex ON ex.suite_id = c.suite_id
JOIN execution_results r2 ON r2.execution_id = ex.id AND r2.test_case_id = c.id
LEFT JOIN evidence ev ON ev.test_case_id = c.id AND ev.execution_id = ex.id
WHERE ex.id = '<execution_id>';
```

## 5. Índices sugeridos

- `users(email)` único.
- `projects(owner_id)`, `projects(deleted_at)`.
- `project_members(project_id, user_id)` único.
- `test_suites(project_id)`, `test_suites(type)`, `test_suites(destructive)`.
- `test_cases(suite_id)`, `test_cases(requirement_id)`.
- `executions(suite_id)`, `executions(status)`, `executions(created_at)`.
- `execution_results(execution_id)`, `execution_results(test_case_id)`, `execution_results(status)`.
- `evidence(execution_id)`, `evidence(test_case_id)`.
- `refresh_tokens(user_id)`, `refresh_tokens(token_hash)` único, `refresh_tokens(family_id)`, `refresh_tokens(expires_at)`.
- `audit_log(user_id)`, `audit_log(action)`, `audit_log(created_at)`.
- `users(token_version)` (para verificação de revogação de access token).

## 6. Diferença entre MVP e futuro

| Entidade | MVP | Futuro |
|---|---|---|
| users | email/senha, RBAC simples | OAuth2, SSO, perfil avançado |
| projects | URL alvo simples | múltiplos ambientes, variáveis de ambiente |
| test_suites | script_reference texto + destructive | versionamento de scripts, integração Git |
| executions | status básico | agendamento, retry automático, paralelismo |
| evidence | caminho local FS | assinatura digital, expiração, criptografia em repouso |

## 7. Proposta de DDL (resumo)

```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'viewer',
    is_active BOOLEAN NOT NULL DEFAULT true,
    token_version INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE refresh_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id),
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    family_id UUID NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP,
    replaced_by_id UUID REFERENCES refresh_tokens(id),
    user_agent TEXT,
    ip_address VARCHAR(45),
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    last_used_at TIMESTAMP
);

CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    target_url VARCHAR(2048) NOT NULL,
    owner_id UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now(),
    deleted_at TIMESTAMP
);

CREATE TABLE project_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id),
    user_id UUID NOT NULL REFERENCES users(id),
    role VARCHAR(50) NOT NULL DEFAULT 'viewer',
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (project_id, user_id)
);

CREATE TABLE test_suites (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    type VARCHAR(50) NOT NULL,
    script_reference TEXT,
    config_json JSONB,
    destructive BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    updated_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE test_cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    suite_id UUID NOT NULL REFERENCES test_suites(id),
    requirement_id VARCHAR(100),
    name VARCHAR(255) NOT NULL,
    steps TEXT,
    expected_result TEXT,
    type VARCHAR(50) NOT NULL,
    order_index INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    suite_id UUID NOT NULL REFERENCES test_suites(id),
    triggered_by UUID NOT NULL REFERENCES users(id),
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    total_cases INTEGER NOT NULL DEFAULT 0,
    passed_cases INTEGER NOT NULL DEFAULT 0,
    failed_cases INTEGER NOT NULL DEFAULT 0,
    error_cases INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE execution_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id UUID NOT NULL REFERENCES executions(id),
    test_case_id UUID NOT NULL REFERENCES test_cases(id),
    status VARCHAR(50) NOT NULL,
    error_message TEXT,
    duration_ms INTEGER,
    executed_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id UUID NOT NULL REFERENCES executions(id),
    test_case_id UUID REFERENCES test_cases(id),
    type VARCHAR(50) NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    file_size_bytes BIGINT,
    mime_type VARCHAR(100),
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    actor_user_id UUID REFERENCES users(id) ON DELETE RESTRICT,
    actor_role VARCHAR(50),
    action VARCHAR(100) NOT NULL,
    result VARCHAR(20) NOT NULL,
    resource_type VARCHAR(100),
    resource_id UUID,
    project_id UUID,
    ip_address VARCHAR(45),
    user_agent TEXT,
    detail JSON,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION prevent_audit_modification() RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only (no UPDATE/DELETE)';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_modification();
CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_modification();
```

---