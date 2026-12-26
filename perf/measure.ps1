<#
.SYNOPSIS
    Runs performance scenarios against the local perf stack and writes the evidence (PERF-004).

.DESCRIPTION
    Starts the compose `perf` profile with request tracing on, seeds it, runs the
    scenario files through the API or in Chrome (perf/runner/main.mjs), and writes
    run.json and spans.jsonl into one new directory under perf/results/runs/.
    Always tears the perf services down, even on failure.

    Exits non-zero when any step fails or any iteration does not complete.
    Works in Windows PowerShell 5.1 and pwsh 7. Needs Docker, Node 22 and, for
    browser scenarios, Chrome. See perf/README.md.

.PARAMETER Scenario
    The ids to run, separated by commas. Default: all.
.PARAMETER Iterations
    Overrides the number of iterations in every scenario file.
.PARAMETER Seasons
    How many seasons of synthetic games and box scores to seed.
.PARAMETER ScenarioDir
    Where the scenario files are. Default: perf/scenarios.
.PARAMETER Out
    The directory to create for the evidence. It must not exist yet.

.EXAMPLE
    powershell -File perf/measure.ps1 -Scenario read-feed,open-home -Iterations 5
#>
param(
    [string[]]$Scenario,
    [ValidateRange(1, [int]::MaxValue)]
    [int]$Iterations,
    [ValidateRange(1, [int]::MaxValue)]
    [int]$Seasons = 5,
    [string]$ScenarioDir,
    [string]$Out
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'stack.ps1')

function Get-FullPath([string]$Path) {
    return $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
}

$runner = @((Join-Path $PSScriptRoot 'runner/main.mjs'), '--port', $backendPort)
if ($Scenario) { $runner += '--scenarios', ($Scenario -join ',') }
if ($Iterations) { $runner += '--iterations', "$Iterations" }
if ($ScenarioDir) { $runner += '--scenario-dir', (Get-FullPath $ScenarioDir) }
if ($Out) { $runner += '--out', (Get-FullPath $Out) }

# A mistake in a scenario file or a parameter is reported before anything is started.
if ((Invoke-Native node ($runner + '--check')) -ne 0) { exit 1 }

$exitCode = 1
$previousTraceDir = $env:PERF_TRACE_DIR
Push-Location $repoRoot
try {
    # Inside the container: on a mount of Docker Desktop, writing spans slows every request.
    $env:PERF_TRACE_DIR = '/tmp'
    Start-PerfStack (Initialize-Results)
    Assert-Compose exec -T backend-perf python scripts/generate_scale_fixture.py --seasons $Seasons
    # The ratings pages read tables that a nightly batch fills in production.
    Assert-Compose exec -T backend-perf python scripts/ratings_refresh.py

    Write-Host "==> running the scenarios"
    $exitCode = Invoke-Native node $runner
    if ($exitCode -eq 0) { Write-Host "==> PASS" } else { Write-Host "==> FAIL" }
}
catch {
    Write-Host "==> ERROR: $($_.Exception.Message)"
    $exitCode = 1
}
finally {
    Stop-PerfStack
    $env:PERF_TRACE_DIR = $previousTraceDir
    Pop-Location
}
exit $exitCode
