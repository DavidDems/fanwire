"""Static checks of the PowerShell scripts (PERF-004 criteria 3 and 14).

Nothing here starts Docker: the scripts are parsed by each PowerShell on this machine, never run.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PERF = Path(__file__).resolve().parents[1]
SHELLS = [shell for shell in ("powershell", "pwsh") if shutil.which(shell)]

# Prints the parse errors, the parameters with their defaults and the dot-sourced commands.
PARSE = r"""
$errors = $null; $tokens = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile('PATH', [ref]$tokens, [ref]$errors)
$parameters = @{}
if ($ast.ParamBlock) {
    foreach ($p in $ast.ParamBlock.Parameters) {
        $parameters[$p.Name.VariablePath.UserPath] = "$($p.DefaultValue)"
    }
}
$dotted = @($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.CommandAst] -and
        "$($node.InvocationOperator)" -eq 'Dot'
}, $true) | ForEach-Object { $_.Extent.Text })
ConvertTo-Json -Compress @{
    errors = @($errors | ForEach-Object { "$_" }); parameters = $parameters; dotted = $dotted
}
"""

pytestmark = pytest.mark.skipif(not SHELLS, reason="no PowerShell is installed")


@pytest.fixture(params=SHELLS)
def parse(request):
    def run(name):
        path = PERF / name
        assert path.is_file(), f"perf/{name} does not exist"
        command = PARSE.replace("PATH", str(path).replace("'", "''"))
        result = subprocess.run(
            [request.param, "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        return json.loads(result.stdout)

    return run


@pytest.mark.parametrize("name", ["measure.ps1", "run.ps1", "stack.ps1"])
def test_the_script_parses(parse, name):
    assert parse(name)["errors"] == []


def test_measure_has_the_four_parameters(parse):
    parameters = parse("measure.ps1")["parameters"]
    assert {"Scenario", "Iterations", "Seasons", "Out"} <= set(parameters)
    assert parameters["Seasons"] == "5"


def test_run_keeps_its_parameters(parse):
    assert parse("run.ps1")["parameters"] == {"Profile": "'smoke'", "MaxRegression": "20"}


@pytest.mark.parametrize("name", ["measure.ps1", "run.ps1"])
def test_the_shared_part_is_dot_sourced(parse, name):
    assert any("stack.ps1" in command for command in parse(name)["dotted"])
