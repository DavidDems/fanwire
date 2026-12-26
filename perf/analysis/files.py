"""Reading JSON files that other tools or people wrote."""

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, NoReturn


class InputError(ValueError):
    """A file or directory that a command cannot work with. The commands exit 2 on it."""


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"), parse_constant=_refuse)
    except OSError as error:
        raise InputError(f"cannot read {path}: {error.strerror}") from error
    except ValueError as error:
        raise InputError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(value, dict):
        raise InputError(f"{path} is not a JSON object")
    return value


def require_keys(value: object, keys: Iterable[str], where: str) -> None:
    if not isinstance(value, dict):
        raise InputError(f"{where} is not an object")
    missing = sorted(set(keys) - value.keys())
    if missing:
        raise InputError(f"{where} has no {', '.join(missing)}")


def _refuse(constant: str) -> NoReturn:
    # Every comparison with NaN is false, so a NaN limit would let everything pass.
    raise ValueError(f"{constant} is not a JSON number")
