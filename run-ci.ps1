# run-ci.ps1 — Execucao sequencial do CI local do Sentinel QA.
#
# Escopo: TASK-003 (lint e build) — backend Python/FastAPI e frontend React/TS/Vite.
#        Fase 0d (testes) — suite pytest do backend, etapa 11.
# Exit code: 0 se todas as etapas passarem; 1 se qualquer etapa falhar.
#
# Garantias:
#   - Execucao sequencial, interrompendo na primeira falha.
#   - $LASTEXITCODE verificado imediatamente apos cada comando externo.
#   - Diretorio de trabalho restaurado em caso de sucesso ou erro.
#   - Nenhuma correcao automatica do codigo (apenas verificacao).
#
# Uso (a partir da raiz do worktree):
#   pwsh run-ci.ps1
#
# Ambientes sem PowerShell 7 (pwsh) ou com politica de execucao que bloqueia
# scripts nao assinados - usar o Windows PowerShell nativo:
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-ci.ps1

$ErrorActionPreference = 'Stop'
$exitCode = 0
$pushedFrontend = $false

try {
    Write-Host "=== ETAPA 1: Backend - virtualenv e instalacao de ruff/mypy ===" -ForegroundColor Cyan
    if (-not (Test-Path .venv\Scripts\python.exe)) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "falha ao criar virtualenv (exit code $LASTEXITCODE)" }
    }
    .venv\Scripts\python.exe -m pip install ruff==0.9.7 mypy==1.11.1
    if ($LASTEXITCODE -ne 0) { throw "falha ao instalar ruff/mypy (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 2: Backend - lint (ruff check) ===" -ForegroundColor Cyan
    .venv\Scripts\ruff.exe check backend/
    if ($LASTEXITCODE -ne 0) { throw "ruff check falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 3: Backend - formatacao (ruff format --check) ===" -ForegroundColor Cyan
    .venv\Scripts\ruff.exe format --check backend/
    if ($LASTEXITCODE -ne 0) { throw "ruff format --check falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 4: Backend - tipos (mypy) ===" -ForegroundColor Cyan
    .venv\Scripts\mypy.exe --config-file backend/pyproject.toml backend/
    if ($LASTEXITCODE -ne 0) { throw "mypy falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 5: Docker Compose - validacao de configuracao ===" -ForegroundColor Cyan
    docker compose config
    if ($LASTEXITCODE -ne 0) { throw "docker compose config falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 6: Docker Compose - build da imagem do backend ===" -ForegroundColor Cyan
    Write-Host "(pode baixar imagem base e dependencias, consumindo cache local do Docker)" -ForegroundColor DarkGray
    docker compose build backend
    if ($LASTEXITCODE -ne 0) { throw "docker compose build backend falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 7: Frontend - instalacao de dependencias ===" -ForegroundColor Cyan
    Push-Location frontend
    $pushedFrontend = $true
    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 8: Frontend - lint (eslint) ===" -ForegroundColor Cyan
    node_modules\.bin\eslint.cmd . --ext .ts,.tsx,.js,.jsx --config eslint.config.js
    if ($LASTEXITCODE -ne 0) { throw "eslint falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 9: Frontend - tipos (tsc --noEmit) ===" -ForegroundColor Cyan
    node_modules\.bin\tsc.cmd --noEmit -p .
    if ($LASTEXITCODE -ne 0) { throw "tsc --noEmit falhou (exit code $LASTEXITCODE)" }

    Write-Host "=== ETAPA 10: Frontend - build (vite build) ===" -ForegroundColor Cyan
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm run build falhou (exit code $LASTEXITCODE)" }
    Pop-Location
    $pushedFrontend = $false

    Write-Host "=== ETAPA 11: Backend - testes (pytest) ===" -ForegroundColor Cyan
    Write-Host "(os testes rodam DENTRO do container: o PostgreSQL nao publica a porta 5432 no host - decisao D-7 do ADR-002)" -ForegroundColor DarkGray
    # O banco de teste (sentinel_qa_test) e criado e destruido pelo conftest.py.
    # O PostgreSQL precisa estar de pe; os demais servicos nao sao necessarios.
    docker compose up -d postgres
    if ($LASTEXITCODE -ne 0) { throw "docker compose up -d postgres falhou (exit code $LASTEXITCODE)" }
    docker compose run --rm --no-deps -T backend pytest tests/ -q
    if ($LASTEXITCODE -ne 0) { throw "pytest falhou (exit code $LASTEXITCODE)" }

    Write-Host "CI_OK: todas as etapas passaram" -ForegroundColor Green
}
catch {
    Write-Host "CI_FALHOU: $($_.Exception.Message)" -ForegroundColor Red
    $exitCode = 1
}
finally {
    if ($pushedFrontend) {
        Pop-Location
        $pushedFrontend = $false
    }
}

exit $exitCode
