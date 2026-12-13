import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from platformdirs import user_config_dir

from domain.errors import CotaError


def config_path() -> Path:
    return Path(user_config_dir("cota")) / "config.yaml"


def load() -> dict[str, Any]:
    path = config_path()
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as e:
        raise CotaError(f"Configuración corrupta en {path}: {e}")
    if not isinstance(data, dict):
        raise CotaError(f"Configuración inválida en {path}: se esperaba un mapa YAML")
    return data


def save(data: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, file_name = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(file_descriptor, "w") as f:
            yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)
        os.chmod(file_name, 0o600)
        os.replace(file_name, path)
    except BaseException:
        Path(file_name).unlink(missing_ok=True)
        raise


def epoch_seconds(ts: float) -> float:
    """Acepta epoch en segundos o milisegundos."""
    ts = float(ts)
    return ts / 1000 if ts > 1e11 else ts


def format_ts(ts: float) -> str:
    return datetime.fromtimestamp(epoch_seconds(ts)).astimezone().isoformat(
        sep=" ", timespec="seconds"
    )
