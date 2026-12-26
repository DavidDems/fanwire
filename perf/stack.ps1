<#
.SYNOPSIS
    The local perf stack, shared by run.ps1 and measure.ps1, which dot-source this file.

.DESCRIPTION
    Functions to start and seed the compose `perf` profile and to remove it again.
    The caller sets $ErrorActionPreference to Stop, works in $repoRoot, and calls
    Stop-PerfStack in a finally block. Works in Windows PowerShell 5.1 and pwsh 7.
#>
$repoRoot = Split-Path -Parent $PSScriptRoot
$results = Join-Path $PSScriptRoot 'results'
$perfServices = @('postgres-perf', 'backend-perf', 'k6')
$backendPort = $env:BACKEND_PERF_PORT
if (-not $backendPort) { $backendPort = '8002' }

function Invoke-Native([string]$Program, [string[]]$Arguments) {
    # Native commands write progress to stderr; judge them by exit code only.
    # Out-Host keeps their output on the console and out of the return value.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Program @Arguments | Out-Host
        return $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previous
    }
}

function Invoke-Compose {
    return Invoke-Native docker (@('compose', '--profile', 'perf') + $args)
}

function Assert-Compose {
    $code = Invoke-Compose @args
    if ($code -ne 0) {
        throw "docker compose $($args -join ' ') failed with exit code $code"
    }
}

function Wait-Healthy([string]$Url, [int]$TimeoutSeconds) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -eq 200) { return }
        }
        catch {
            # Not up yet (migrations still running, or the port not bound).
        }
        Start-Sleep -Seconds 2
    }
    throw "backend-perf did not answer $Url within $TimeoutSeconds seconds"
}

# Creates perf/results and returns the mount that lets a container write to it.
function Initialize-Results {
    New-Item -ItemType Directory -Force -Path $results | Out-Null
    if ($IsLinux -or $IsMacOS) {
        # The k6 image runs as a non-root user and writes the summary here.
        & chmod 0777 $results
    }
    return "$((Resolve-Path $results).Path):/out"
}

# Ends with a healthy backend-perf and a seeded database.
function Start-PerfStack([string]$ResultsMount) {
    Write-Host "==> building backend-perf"
    Assert-Compose build backend-perf

    # First: backend-perf reads the JWKS on its first verify. backend-perf
    # mounts perf/results read-only, so the mint gets its own writable mount.
    Write-Host "==> minting perf ID tokens"
    Assert-Compose run --rm --no-deps -e ENVIRONMENT=perf -v $ResultsMount backend-perf `
        python scripts/mint_perf_tokens.py --count 300 --out-dir /out

    Write-Host "==> starting postgres-perf and backend-perf"
    Assert-Compose up -d backend-perf
    $healthUrl = "http://localhost:$backendPort/health"
    Write-Host "==> waiting for $healthUrl"
    Wait-Healthy -Url $healthUrl -TimeoutSeconds 180

    Write-Host "==> seeding"
    Assert-Compose exec -T backend-perf python scripts/seed_perf.py
}

function Stop-PerfStack {
    Write-Host "==> tearing down the perf profile"
    # rm -v first so postgres-perf's anonymous data volume goes with it, then
    # down to stop and remove what is left. Both are limited to the perf
    # services, so a dev stack running in the same project is left alone.
    Invoke-Compose rm --force --stop --volumes @perfServices | Out-Null
    Invoke-Compose down @perfServices | Out-Null
}
