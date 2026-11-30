"""Every Postgres advisory-lock key under backend/app is distinct.

PREDICTIONS-004 adds `PREDICTIONS_LOCK_KEY = 8_315_402_771_010` next to
app.migrate.MIGRATION_LOCK_KEY (..._001) and
app.events.load_handler.LOAD_LOCK_KEY (..._002). The keys are read from the
source, not imported, so a key a later unit adds is checked too.
"""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

from app import migrate
from app.events import load_handler
from app.predictions import settlement

_APP_DIR = Path(__file__).resolve().parents[1] / "app"


def _lock_keys(source: str) -> list[tuple[str, int]]:
    """Every `<NAME>_LOCK_KEY = <int>` assignment (annotated or not)."""
    found: list[tuple[str, int]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not (isinstance(value, ast.Constant) and type(value.value) is int):
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id.endswith("_LOCK_KEY"):
                found.append((target.id, value.value))
    return found


def _all_lock_keys() -> list[tuple[str, str, int]]:
    return [
        (path.relative_to(_APP_DIR).as_posix(), name, value)
        for path in sorted(_APP_DIR.rglob("*.py"))
        for name, value in _lock_keys(path.read_text(encoding="utf-8"))
    ]


def test_the_scan_reads_every_assignment_form():
    assert _lock_keys("A_LOCK_KEY = 1_000\nB_LOCK_KEY: int = 2\nC_LOCK_KEY: Final = 3\n") == [
        ("A_LOCK_KEY", 1000),
        ("B_LOCK_KEY", 2),
        ("C_LOCK_KEY", 3),
    ]
    assert _lock_keys("OTHER = 4\nX_LOCK_KEY = 'text'\n") == []


def test_the_predictions_lock_key():
    assert settlement.PREDICTIONS_LOCK_KEY == 8_315_402_771_010
    assert settlement.PREDICTIONS_LOCK_KEY != migrate.MIGRATION_LOCK_KEY
    assert settlement.PREDICTIONS_LOCK_KEY != load_handler.LOAD_LOCK_KEY


def test_the_scan_sees_the_known_keys():
    found = {(path, name): value for path, name, value in _all_lock_keys()}
    assert found[("migrate.py", "MIGRATION_LOCK_KEY")] == migrate.MIGRATION_LOCK_KEY
    assert found[("events/load_handler.py", "LOAD_LOCK_KEY")] == load_handler.LOAD_LOCK_KEY
    assert (
        found[("predictions/settlement.py", "PREDICTIONS_LOCK_KEY")]
        == settlement.PREDICTIONS_LOCK_KEY
    )


def test_no_two_lock_keys_share_a_value():
    keys = _all_lock_keys()
    counts = Counter(value for _, _, value in keys)
    clashes = [(path, name, value) for path, name, value in keys if counts[value] > 1]
    assert clashes == []
