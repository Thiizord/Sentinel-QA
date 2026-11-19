# PROJECT_CONTEXT.md — Sentinel QA

## 1. Visão

O Sentinel QA é uma plataforma independente de automação de testes de qualidade (QA Automation) e testes de segurança web (Web Security Testing). A plataforma permite que equipes de QA e segurança criem, executem e acompanhem suites de testes funcionais e de segurança contra aplicações web alvo, com relatórios consolidados de resultados e evidências.

O produto é entregue como uma aplicação autônoma, hospedada sob controle do cliente, sem dependência de serviços externos de Inteligência Artificial.

## 2. Objetivos

| Objetivo | Descrição |
|---|---|
| OBJ-01 | Permitir cadastro e gerenciamento de projetos de teste, cada um vinculado a uma ou mais aplicações web alvo. |
| OBJ-02 | Permitir criação e edição de suítes de teste funcionais (E2E) e de segurança (scanning). |
| OBJ-03 | Executar testes de forma assíncrona, controlada e isolada, com captura de evidências (screenshots, vídeos, logs, relatórios de scanner). |
| OBJ-04 | Fornecer dashboard com status de execuções, tendências de falhas e relatórios de segurança por projeto. |
| OBJ-05 | Garantir rastreabilidade completa entre requisitos, casos de teste, execuções, resultados e evidências. |
| OBJ-06 | Operar sem integração com IA no produto; Nemotron e MiniMax são ferramentas de apoio ao desenvolvimento interno apenas. |

## 3. Escopo

### In-scope (MVP)
- Gerenciamento de usuários, perfis e projetos.
- Cadastro de suítes de teste funcionais baseadas em scripts Playwright.
- Cadastro de suítes de teste de segurança baseadas em regras de scanner (ex: OWASP ZAP).
- Execução sob demanda de suítes, com fila de jobs (Celery + Redis) e status em tempo real.
- Armazenamento de resultados por execução e geração de relatório consolidado.
- Armazenamento de evidências (screenshots, vídeos, logs, relatórios de scanner).
- API REST para integração com frontend e clientes externos (FastAPI).
- Autenticação baseada em JWT e controle de acesso baseado em papel (RBAC).

### Fora de escopo (MVP e futuro próximo)
- Integração com qualquer modelo de IA generativa como parte do produto (Nemotron, MiniMax ou outros).
- Execução de testes em aplicações não-web (desktop, mobile, API-only sem frontend).
- CI/CD nativo integrado a GitHub Actions, GitLab CI ou Azure DevOps (pode ser feito via API REST).
- Execução distribuída em cluster de nós de teste (nó único para MVP).

## 4. Princípios do projeto

1. **Produto sem IA:** Nenhum modelo de IA está embutido ou exposto na plataforma. Nemotron e MiniMax são usados apenas pela equipe de engenharia durante o desenvolvimento.
2. **Independência:** A plataforma é autônoma e pode ser implantada em qualquer ambiente controlado pelo cliente.
3. **Modularidade:** Cada módulo tem responsabilidade única e comunica-se por contratos bem definidos.
4. **Rastreabilidade:** Todo requisito rastreia para caso(s) de teste, execução(ões), resultado(s) e evidência(s).
5. **Segurança por design:** Execução controlada de testes, isolamento de alvos, prevenção de SSRF e proteção de credenciais.
6. **MVP demonstrável:** Cada entrega gera algo que pode ser executado e validado por um usuário final.

## 5. Restrições

- Não utilizar IA integrada ao produto.
- Não implementar código nesta fase (apenas documentos de proposta).
- Não modificar o README.md do repositório principal.
- Não acessar nem modificar o worktree `sentinel-minimax`.
- Não fazer merge nem alterar a branch `main` do repositório principal.

## 6. Glossário

| Termo | Definição |
|---|---|
| Projeto | Agrupamento lógico de suítes de teste vinculado a uma aplicação web alvo. |
| Suíte de teste | Conjunto de casos de teste com objetivo comum (funcional ou segurança). |
| Caso de teste | Unidade individual de validação com passos, entrada e resultado esperado. |
| Execução | Instância de corrida de uma suíte em um momento específico. |
| Resultado | Status (passou/falhou/erro) de um caso de teste dentro de uma execução. |
| Evidência | Artefato gerado durante execução (screenshot, vídeo, log, relatório de scanner). |
| Motor de execução | Componente responsável por disparar Playwright ou scanner de segurança. |
| Worker Celery | Processo assíncrono que consome tasks da fila Redis e dispara motores de teste. |

---