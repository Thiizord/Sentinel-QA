# Sensure o Docker Desktop de pe e o stack do Compose ativo.
# O Docker Desktop tem derrubado o daemon repetidamente nesta maquina; este
# script reativa o daemon, espera a engine responder e sobe os containers.

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host '=== 1/4 Docker Desktop ==='
$exe = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
$running = Get-Process -Name 'Docker Desktop' -ErrorAction SilentlyContinue
if (-not $running) {
    if (Test-Path $exe) {
        Start-Process -FilePath $exe
        Write-Host 'Docker Desktop iniciado.'
    } else {
        Write-Host "ERRO: executavel nao encontrado em $exe"
        exit 1
    }
}

Write-Host '=== 2/4 aguardando a engine ==='
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    docker info > $null 2>&1
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Start-Sleep -Seconds 5
}
if (-not $ok) {
    Write-Host 'ERRO: a engine do Docker nao respondeu em 200s.'
    exit 1
}
Write-Host 'Engine pronta.'

Write-Host '=== 3/4 compose up -d ==='
docker compose up -d
if ($LASTEXITCODE -ne 0) { Write-Host 'ERRO: compose up falhou.'; exit 1 }

Write-Host '=== 4/4 aguardando os healthchecks ==='
for ($i = 0; $i -lt 30; $i++) {
    $pending = docker compose ps --format '{{.Service}}:{{.Health}}' | Where-Object { $_ -notmatch ':healthy$' }
    if (-not $pending) { break }
    Start-Sleep -Seconds 5
}
docker compose ps --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'
