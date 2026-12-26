<#
.SYNOPSIS
    The local load test (PERF-001): one line, no AWS or Cognito traffic.

.DESCRIPTION
    Mints local perf ID tokens, brings up the compose `perf` profile
    (postgres-perf, backend-perf), waits for backend-perf's /health, seeds it,
    runs k6 against it. For the load profile only, it compares the
    per-endpoint P95/P99 with the previous load run on this machine
    (perf/results/baseline-load.json; the first passing run stores it).
    smoke and stress are judged by their k6 thresholds alone and never read
    or write a baseline. Always tears the perf services down, even on failure.

    Exits non-zero when a k6 threshold fails or, for load, an endpoint
    regressed by more than -MaxRegression percent. Works in Windows PowerShell 5.1 and pwsh 7.
    See perf/README.md.

.EXAMPLE
    powershell -File perf/run.ps1 -Profile smoke
#>
param(
    [ValidateSet('smoke', 'load', 'stress')]
    [string]$Profile = 'smoke',
    [double]$MaxRegression = 20
)

$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'stack.ps1')

$exitCode = 1
Push-Location $repoRoot
try {
    $resultsMount = Initialize-Results
    $summaryFile = Join-Path $results "summary-$Profile.json"
    $baselineFile = Join-Path $results "baseline-$Profile.json"
    if (Test-Path $summaryFile) { Remove-Item -Force $summaryFile }

    Start-PerfStack $resultsMount

    Write-Host "==> running k6 ($Profile)"
    $k6Code = Invoke-Compose run --rm --no-deps k6 run --env PROFILE=$Profile fanwire.js
    if ($k6Code -ne 0) {
        Write-Host "k6 exited with $k6Code (a threshold failed or the run was aborted)"
    }

    if (-not (Test-Path $summaryFile)) {
        throw "k6 wrote no summary at $summaryFile"
    }

    $compareCode = 0
    if ($Profile -ne 'load') {
        # Too few samples (smoke) or a variable duration (stress) for a
        # percentage comparison: k6's thresholds are the whole verdict.
        Write-Host "==> skipping the comparison: only load is compared ($Profile is judged by its k6 thresholds)"
    }
    elseif ($k6Code -ne 0 -and -not (Test-Path $baselineFile)) {
        # Never store a failed run as the baseline.
        Write-Host "==> skipping the comparison: no baseline yet, and this run failed"
    }
    else {
        Write-Host "==> comparing with the $Profile baseline"
        $compareCode = Invoke-Compose run --rm --no-deps -v $resultsMount backend-perf `
            python scripts/perf_compare.py --run "/out/summary-$Profile.json" `
            --baseline "/out/baseline-$Profile.json" --max-regression $MaxRegression
    }

    if ($k6Code -eq 0 -and $compareCode -eq 0) {
        Write-Host "==> PASS"
        $exitCode = 0
    }
    else {
        Write-Host "==> FAIL (k6 exit $k6Code, compare exit $compareCode)"
    }
}
catch {
    Write-Host "==> ERROR: $($_.Exception.Message)"
    $exitCode = 1
}
finally {
    Stop-PerfStack
    Pop-Location
}
exit $exitCode
