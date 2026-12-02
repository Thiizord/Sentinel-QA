# Sentinel QA

Plataforma independente de QA Automation e Web Security Testing.

## Escopo

O Sentinel QA é uma plataforma dedicada à automação de testes de qualidade e testes de segurança web. O produto é independente e **não terá integração com Inteligência Artificial (IA)** como parte de sua entrega ou funcionamento.

Os modelos Nemotron e MiniMax são utilizados **exclusivamente como ferramentas de apoio durante o desenvolvimento** pela equipe de engenharia. Eles não fazem parte do produto, não estão embutidos na aplicação e não são expostos aos usuários finais.

## Status

**Fase 2 (Identidade e Acesso) concluída.** O backend FastAPI implementa autenticação
JWT com refresh rotativo, RBAC global, escopo de acesso por projeto, trilha de
auditoria append-only, CRUD de usuários, CORS e security headers.

Endpoints disponíveis: `/auth/*`, `/users`, `/users/me`, `/users/{id}`,
`/projects`, `/projects/{id}`, `/admin/audit`, `/health`.

**Fase 3 (Projetos e Suítes) a iniciar.** O frontend ainda é apenas o esqueleto
do scaffold Vite/TypeScript, sem telas implementadas.

O histórico de commits por subtarefa e as decisões de arquitetura estão
registrados em `docs/adr/` no worktree de documentação.