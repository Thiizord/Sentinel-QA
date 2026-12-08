# SECURITY_DESIGN.md — Sentinel QA

Este documento aborda dois pilares:
1. **Segurança da própria plataforma** (autenticação, autorização, exposição de dados).
2. **Execução controlada dos testes** (isolamento, prevenção de SSRF, execução destrutiva, credenciais sensíveis).

O backend é implementado em Python + FastAPI. Todos os controles de segurança são aplicados na camada da API FastAPI e no worker Celery.

## 1. Segurança da plataforma

### 1.1 Autenticação e autorização
- Autenticação via JWT (access token stateless de curta duração, ex: 15 min) e refresh token obrigatório com rotação e revogação em banco (modelo híbrido). Ver ADR-001 e ADR-002.
- Senhas armazenadas com bcrypt (fator de custo ≥ 12).
- RBAC com três papéis: `admin`, `manager`, `viewer`.
- O access token inclui a claim `tv` (`token_version`): `get_current_user` rejeita tokens cujo `tv` não coincida com `users.token_version`, permitindo revogação em massa (logout global, troca de senha, desativação).
- Endpoints protegidos por middleware de autenticação e autorização (FastAPI Dependencies).
- Senha nunca retornada em respostas da API.

### 1.2 Proteção contra ataques comuns
- **RBAC global implementado (IAM-07):** `admin` detém 9 permissões globais (`user:read`, `user:create`, `user:update`, `user:delete`, `user:change_role`, `user:deactivate`, `user:reset_password`, `audit:read`, `project:read_all`); `manager` e `viewer` não possuem permissões globais (apenas por projeto, via `require_project_access` no IAM-08).
- **CORS:** Implementado em IAM-12 (commit `47aa134`). Middleware condicional: só é adicionado quando `CORS_ORIGINS` está configurado; `"*"` é rejeitado no startup quando `allow_credentials=True`.
- **Rate limiting:** Implementado em IAM-05 para `/auth/login` (100/min por IP via slowapi). Demais endpoints permanecem sem rate limit no MVP.
- **Security headers:** Implementado em IAM-12. `SecurityHeadersMiddleware` adiciona X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Content-Security-Policy e Permissions-Policy em todas as respostas; HSTS condicional a `APP_ENV=production`.
- **CSRF para refresh token via cookie:** Se o refresh token for enviado em cookie `httpOnly`/`SameSite`, o endpoint de refresh deve ser protegido contra CSRF (ex: header customizado `X-Refresh-Token` ou padrão de token duplo). Ver ADR-002, decisão IAM-12.

#### Require_project_access (implementado — IAM-08)

O controle de acesso por projeto foi implementado no IAM-08 (commit `e30b268`), sobre o esqueleto de TASK-011 (commit `1b4b58e`). Regras:

- Admin global (`users.role='admin'`): bypass em qualquer projeto (auditado como `access.bypass`).
- Manager/viewer: acessam apenas projetos onde estão em `project_members`.
- Projeto inexistente ou projeto sem acesso: 404 (nunca 403), para evitar enumeração de IDs (ADR-002 D-B).

#### Transporte do refresh token

No MVP sem frontend React, o refresh token viaja no body das requisições `/auth/login`, `/auth/refresh` e `/auth/logout`. A migração para cookie `httpOnly` + CSRF protection fica em FE-02.
- **API_INTERNAL_KEY:** Variável de ambiente usada para autenticação entre serviços internos do backend (ex: worker Celery comunicando-se com a API) quando não houver contexto de usuário. Nunca exposta ao frontend nem ao cliente final.
- **Helmet equivalente:** Headers de segurança via middleware (Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Strict-Transport-Security).
- **Validação de entrada:** Todos os dados de entrada validados com schemas Pydantic. URLs de alvo devem ser HTTP/HTTPS válidos e não apontar para endereços internos (veja SSRF abaixo).
- **Sanitização de saída:** Dados exibidos no frontend escapados para prevenir XSS refletido.

### 1.3 Exposição de credenciais
- Credenciais de usuários da plataforma: apenas hash bcrypt no banco. Nunca texto plano.
- Credenciais de aplicações alvo (se necessárias para login em testes): armazenadas como secrets criptografados no banco (AES-256 ou equivalente), com chave gerenciada por variável de ambiente ou vault externo.
- Logs da aplicação nunca devem gravar tokens, senhas ou secrets. Mascarar campos sensíveis antes de logar.
- Variáveis de ambiente com secrets não commitadas no repositório (usar `.env` não versionado ou secret manager).

## 2. Execução controlada dos testes

### 2.1 Prevenção de SSRF (Server-Side Request Forgery)
Os motores de teste (Playwright, ZAP, axe-core, Lighthouse) são disparados pelo worker Celery contra URLs de alvo fornecidas pelo usuário. Isso cria risco de SSRF se o atacante puder fazer a plataforma acessar recursos internos.

**Controles obrigatórios:**
1. **Validação de URL de alvo:** Apenas esquemas `http` e `https` permitidos. Bloquear `file://`, `ftp://`, `gopher://`, `dict://`, `localhost`, `127.0.0.0/8`, `::1`, `169.254.0.0/16` (metadata cloud), `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
2. **Lista de bloqueio de hosts:** Endereços internos, metadados de nuvem (AWS, Azure, GCP), localhost e IPs reservados são rejeitados antes de enfileirar a task Celery.
3. **Permitir lista (allowlist) opcional:** Em ambientes de produção, o administrador pode definir uma allowlist explícita de domínios/IPs permitidos para varredura.
4. **Isolamento de rede do motor de execução:** Rodar Playwright/ZAP em container com rede restrita (sem acesso à rede interna da empresa, apenas à rede de destino autorizada).
5. **User-Agent customizado:** Identificar requisições da plataforma como `SentinelQA-Bot/1.0` para permitir bloqueio por parte do alvo, se desejado.

### 2.2 Acesso fora do escopo
Os testes devem atingir apenas a aplicação alvo declarada no projeto.

**Controles:**
- A URL base do projeto é validada no cadastro (endpoint `POST /projects`).
- Durante a execução, o motor de teste não deve seguir redirecionamentos para domínios diferentes do alvo, a menos que explicitamente autorizado na configuração da suíte.
- Caso o teste tente acessar recurso fora do escopo, o worker Celery deve abortar a execução e registrar evento de segurança.
- Logs de execução incluem a URL acessada por cada caso de teste, permitindo auditoria.

### 2.3 Execução destrutiva
Testes de segurança (scanning) e funcionais podem enviar dados ao alvo (formulários, requisições POST/PUT/DELETE). Existe risco de alteração acidental ou maliciosa de dados de produção.

**Controles:**
- **Modo somente-leitura por padrão:** Suítes de segurança são configuradas como passive/safe por padrão. Apenas suítes marcadas explicitamente como `destructive: true` podem enviar métodos mutativos.
- **Confirmação explícita:** Execução de suíte destrutiva requer confirmação adicional no frontend (checkbox "Entendo que isso pode alterar dados do alvo").
- **Ambiente de alvo recomendado:** A plataforma deve alertar o usuário se o `target_url` parece ser de produção (ex: contém `prod`, `production`, não é `localhost`/`staging`).
- **Limite de requisições:** Configuração de `max_requests` por execução para evitar sobrecarregar o alvo.
- **Timeout rígido:** Tempo máximo de execução por suíte (ex: 30 min). Após o timeout, o worker Celery encerra o processo.

### 2.4 Isolamento de execução
- Cada execução roda em task Celery separada, em processo isolado do worker principal.
- Playwright roda em modo headless, sem sandbox desabilitado, em container dedicado quando possível.
- Nenhum acesso ao sistema de arquivos do servidor host além do diretório de evidências configurado.
- Variáveis de ambiente do worker não expõem credenciais do servidor para o processo do teste.

### 2.5 Armazenamento e acesso a evidências
- Evidências são armazenadas fora da raiz web pública (sistema de arquivos local no MVP).
- Acesso a evidências apenas via API autenticada (FastAPI), com verificação de permissão (usuário deve ter acesso ao projeto/execução).
- URLs de download são temporários ou exigem token de autenticação.
- Evidências contendo dados sensíveis (ex: telas com credenciais visíveis) devem ser revisadas antes de compartilhamento.

## 3. Controles específicos resumidos

| Risco | Controle | Implementação sugerida |
|---|---|---|
| SSRF | Validação e bloqueio de URL | Middleware Pydantic/FastAPI antes de enfileirar task Celery; regex + allowlist de hosts |
| Acesso fora do escopo | Restrição de domínio | Verificar host da URL alvo contra domínio declarado no projeto |
| Execução destrutiva | Modo seguro padrão + confirmação | Campo `destructive` na suíte; confirmação no frontend |
| Exposição de credenciais | Criptografia + não logar | Secrets criptografados (AES-256); máscara em logs; bcrypt para senhas |
| Ataque à plataforma | CORS, rate limiting, security headers | `CORSMiddleware`, `slowapi`, middleware customizado FastAPI |
| Isolamento de execução | Processo separado por task Celery | Docker ou worker isolado; timeout de processo |

## 4. Diferença entre MVP e futuro

| Controle | MVP | Futuro |
|---|---|---|
| SSRF | Bloqueio de IPs privados + allowlist opcional | Lista de bloqueio dinâmica, integração com threat intelligence |
| Credenciais alvo | Criptografia local (AES) | HashiCorp Vault / AWS Secrets Manager / Azure Key Vault |
| Auditoria | Logs básicos de execução + log de auditoria imutável (append-only) com quem executou o quê (Fase 2, ver ADR-002) | Log de auditoria avançado com integração SIEM |
| Isolamento | Task Celery isolada | Containers efêmeros por execução (rootless) |
| Destrutivo | Confirmação no frontend | Assinatura digital de aprovação por gerente |
| Rate limiting | 100 req/min autenticação, 1000 req/min API geral (Fase 2, ver ADR-002) | Limite dinâmico por usuário/IP integrado ao IAM |

---