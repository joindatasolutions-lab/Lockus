# PostgreSQL temporal local: una sola BD de aplicacion permanece en GCP.
# Requiere Windows sin admin. No lee .env ni instala servicios de Windows.
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$PytestArguments)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$portableRoot = Join-Path $repoRoot 'tools/postgresql'
$pgBin = Join-Path $portableRoot 'pgsql/bin'
$runRoot = [IO.Path]::GetFullPath((Join-Path $repoRoot 'tools/run'))
$clusterDir = Join-Path $runRoot ('test-postgres-' + [Guid]::NewGuid().ToString('N'))
$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
$uv = if ($uvCommand) { $uvCommand.Source } else { Join-Path $repoRoot 'tools/python/bin/uv.exe' }
if (-not (Test-Path -LiteralPath $uv)) { throw 'Instala uv antes de ejecutar scripts/test.ps1.' }

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Fallo $Executable (codigo $LASTEXITCODE)." }
}

if (-not (Test-Path -LiteralPath (Join-Path $pgBin 'postgres.exe'))) {
    $archive = Join-Path $repoRoot 'tools/tmp/postgresql-18.6-5-windows-x64-binaries.zip'
    New-Item -ItemType Directory -Force -Path (Split-Path $archive), $portableRoot | Out-Null
    if (-not (Test-Path -LiteralPath $archive)) {
        Invoke-WebRequest -UseBasicParsing -Uri (
            'https://get.enterprisedb.com/postgresql/postgresql-18.6-5-windows-x64-binaries.zip'
        ) -OutFile $archive
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $portableRoot -Force
}

$previousTestUrl = $env:TEST_DATABASE_URL
$previousCache = $env:UV_CACHE_DIR
$started = $false
$exitCode = 1
Push-Location $repoRoot
try {
    New-Item -ItemType Directory -Force -Path $clusterDir | Out-Null
    Invoke-Checked (Join-Path $pgBin 'initdb.exe') @(
        '-D', $clusterDir, '-U', 'lockus_test', '-A', 'trust', '-E', 'UTF8', '--no-locale'
    )
    # Select an unused local port; the cluster never listens on external interfaces.
    $listener = New-Object System.Net.Sockets.TcpListener([Net.IPAddress]::Loopback, 0)
    $listener.Start()
    $testPort = $listener.LocalEndpoint.Port
    $listener.Stop()
    # pg_ctl start falla en el sandbox de Codex al crear el token restringido.
    $serverLog = Join-Path $clusterDir 'server.log'
    $postgres = Start-Process -FilePath (Join-Path $pgBin 'postgres.exe') `
        -ArgumentList '-D', ('"{0}"' -f $clusterDir), '-h', '127.0.0.1', '-p', "$testPort" `
        -WindowStyle Hidden -PassThru -RedirectStandardError $serverLog
    $started = $true
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        & (Join-Path $pgBin 'pg_isready.exe') -h 127.0.0.1 -p $testPort -q
        if ($LASTEXITCODE -eq 0) {
            $ready = $true
            break
        }
        if ($postgres.HasExited) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) {
        if (Test-Path -LiteralPath $serverLog) { Get-Content -LiteralPath $serverLog }
        throw 'El PostgreSQL temporal no llego a aceptar conexiones.'
    }
    Invoke-Checked (Join-Path $pgBin 'createdb.exe') @(
        '-h', '127.0.0.1', '-p', "$testPort", '-U', 'lockus_test', 'lockus_test'
    )
    $env:TEST_DATABASE_URL = "postgresql+psycopg://lockus_test@127.0.0.1:$testPort/lockus_test"
    $env:UV_CACHE_DIR = Join-Path $repoRoot 'tools/uv-cache'
    Invoke-Checked $uv @('run', 'ruff', 'check', '.')
    Invoke-Checked $uv @('run', 'ruff', 'format', '--check', '.')
    Invoke-Checked $uv @('run', 'mypy', 'src')
    Invoke-Checked $uv (@('run', 'pytest') + $PytestArguments)
    $exitCode = 0
} finally {
    if ($started) {
        & (Join-Path $pgBin 'pg_ctl.exe') -D $clusterDir -m fast -w stop
        if ($LASTEXITCODE -ne 0 -and -not $postgres.HasExited) {
            Stop-Process -Id $postgres.Id
            $postgres.WaitForExit()
        }
    }
    $env:TEST_DATABASE_URL = $previousTestUrl
    $env:UV_CACHE_DIR = $previousCache
    Pop-Location
    # Only delete this invocation's generated cluster inside tools/run.
    $resolvedCluster = [IO.Path]::GetFullPath($clusterDir)
    if ((Split-Path $resolvedCluster -Parent) -ne $runRoot -or
        (Split-Path $resolvedCluster -Leaf) -notmatch '^test-postgres-[a-f0-9]{32}$') {
        throw 'La ruta temporal no pertenece a tools/run; no se elimina.'
    }
    if (Test-Path -LiteralPath $resolvedCluster) {
        Remove-Item -LiteralPath $resolvedCluster -Recurse -Force
    }
}
exit $exitCode
