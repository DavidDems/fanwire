"""The import boundary around the scraper's upload (EVENTS-021,
.ai/tasks/EVENTS-021/task.json).

app/results may import `app.events.upload_check` beside `app.events.dataset`,
and nothing in it imports load_handler, refresh_handler, nba_history,
schedule or models: importing those on the PC drags in kagglehub and the
models. `app.events.upload_check` itself imports only the standard library
and botocore. Read from the source with `ast`, so nothing is imported.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_RESULTS_DIR = _BACKEND_DIR / "app" / "results"
_UPLOAD_CHECK = _BACKEND_DIR / "app" / "events" / "upload_check.py"
_FORBIDDEN = ("load_handler", "refresh_handler", "nba_history", "schedule", "models")


def _imported_modules(file: Path) -> list[str]:
    """Every absolute module a file's imports name, `from pkg import name`
    reported both as `pkg` and as `pkg.name`; relative imports are named
    against the file's own package."""
    tree = ast.parse(file.read_text(encoding="utf-8"), str(file))
    package = ".".join(file.relative_to(_BACKEND_DIR).with_suffix("").parts[:-1])
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.rsplit(".", node.level - 1)[0] if node.level > 1 else package
                module = f"{base}.{node.module}" if node.module else base
            else:
                module = node.module or ""
            found.append(module)
            found.extend(f"{module}.{alias.name}" for alias in node.names)
    return found


def _is(module: str, name: str) -> bool:
    return module == name or module.startswith(f"{name}.")


def test_the_upload_module_uses_the_shared_check() -> None:
    modules = _imported_modules(_RESULTS_DIR / "upload.py")

    assert any(_is(m, "app.events.upload_check") for m in modules), modules


def test_nothing_in_app_results_imports_the_loader_side_of_app_events() -> None:
    files = sorted(_RESULTS_DIR.glob("*.py"))
    assert _RESULTS_DIR / "upload.py" in files
    for file in files:
        for module in _imported_modules(file):
            for name in _FORBIDDEN:
                assert not _is(module, f"app.events.{name}"), f"{file.name} imports {module}"


def test_app_results_imports_from_app_events_only_dataset_and_upload_check() -> None:
    for file in sorted(_RESULTS_DIR.glob("*.py")):
        for module in _imported_modules(file):
            if _is(module, "app.events") and module != "app.events":
                assert _is(module, "app.events.dataset") or _is(
                    module, "app.events.upload_check"
                ), f"{file.name} imports {module}"


def test_upload_check_imports_only_the_standard_library_and_botocore() -> None:
    for module in _imported_modules(_UPLOAD_CHECK):
        top = module.split(".")[0]
        assert top in sys.stdlib_module_names or top in {"__future__", "botocore"}, (
            f"upload_check.py imports {module}"
        )
