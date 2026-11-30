"""PREDICTIONS-001: the connection rule for app.predictions.

No module reaches past another module's interface into its concrete tables
(wiki/CodeContext/Modules/0x00-architecture.md, Connection rule). This test
reads every source file under backend/app/predictions/ and checks its import
lines; it stays in the suite for every later predictions unit.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

_FORBIDDEN = frozenset(
    {
        "app.events.models",
        "app.users.models",
        "app.posts.models",
        "app.media.models",
        "app.notifications.models",
    }
)


def _package_dir() -> Path:
    package = importlib.import_module("app.predictions")
    return Path(package.__file__).resolve().parent


def _imported_modules(source: str, package: str = "app.predictions") -> set[str]:
    """Every module a file imports, `from X import Y` counting as X and X.Y.

    Relative imports are resolved against `package`, the file's own package.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".")[: len(package.split(".")) - node.level + 1]
                base = ".".join(parts + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


def _package_of(path: Path, package_dir: Path) -> str:
    relative = path.relative_to(package_dir).parent.parts
    return ".".join(("app", "predictions", *relative))


def _offends(module: str) -> bool:
    return any(module == bad or module.startswith(bad + ".") for bad in _FORBIDDEN)


def test_the_scan_sees_the_package_sources():
    files = sorted(path.name for path in _package_dir().rglob("*.py"))
    assert {"__init__.py", "schemas.py", "routes.py", "dependencies.py"} <= set(files)


def _assert_the_scan_catches_every_import_form():
    """Guards the scanner: an import it cannot see would pass the real test."""
    for line in (
        "import app.users.models",
        "from app.users.models import User",
        "from app.users import models",
        "from app.events import models as events_models",
        "from ..users import models",
        "from ..posts.models import Post",
    ):
        assert any(_offends(m) for m in _imported_modules(line)), line
    assert not any(_offends(m) for m in _imported_modules("from app.users.schemas import X"))


def test_no_predictions_file_imports_another_modules_models():
    package_dir = _package_dir()
    _assert_the_scan_catches_every_import_form()
    offenders = []
    for path in sorted(package_dir.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        for module in _imported_modules(source, _package_of(path, package_dir)):
            if _offends(module):
                offenders.append(f"{path.name}: {module}")
    assert offenders == []
