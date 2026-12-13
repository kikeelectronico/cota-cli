"""Manifest YAML + flags: carga, fusión (los flags pisan al manifest) y validación."""
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, ValidationError

from domain.errors import EXIT_USAGE, CotaError


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise CotaError(f"Manifesto inválido ({path}): {e}", EXIT_USAGE)
    except OSError as e:
        raise CotaError(f"No se pudo leer el manifest {path}: {e}", EXIT_USAGE)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise CotaError(f"El manifesto {path} debe ser un mapa YAML (clave: valor)", EXIT_USAGE)
    return data


def parse_config(raw: Optional[str]) -> Optional[dict[str, Any]]:
    if raw is None:
        return None
    try:
        if raw.startswith("@"):
            value = yaml.safe_load(Path(raw[1:]).read_text())
        else:
            value = yaml.safe_load(raw)
    except (yaml.YAMLError, OSError) as e:
        raise CotaError(f"--config inválido: {e}", EXIT_USAGE)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise CotaError("--config debe ser un objeto (clave: valor)", EXIT_USAGE)
    return value


def _deep_set(target: dict, dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    for part in parts[:-1]:
        nxt = target.setdefault(part, {})
        if not isinstance(nxt, dict):
            raise CotaError(f"--set {dotted}: '{part}' ya existe y no es un objeto", EXIT_USAGE)
        target = nxt
    target[parts[-1]] = value


def parse_sets(items: Optional[list[str]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for item in items or []:
        if "=" not in item:
            raise CotaError(f"--set espera clave=valor, recibido: {item!r}", EXIT_USAGE)
        key, raw = item.split("=", 1)
        key = key.strip()
        if not key:
            raise CotaError(f"--set con clave vacía: {item!r}", EXIT_USAGE)
        try:
            value = yaml.safe_load(raw)
        except yaml.YAMLError:
            value = raw
        result[key] = value
    return result


def merge_data(
    manifest: Optional[Path],
    flags: dict[str, Any],
    sets: Optional[dict[str, Any]] = None,
    path_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    data: dict[str, Any] = {}
    if manifest:
        data = load_manifest(manifest)
        for f in path_fields:
            v = data.get(f)
            if isinstance(v, str) and not Path(v).is_absolute():
                data[f] = str((manifest.resolve().parent / v).resolve())
    data.update({k: v for k, v in flags.items() if v is not None})
    if sets:
        config = data.get("config")
        if config is None:
            config = {}
        if not isinstance(config, dict):
            raise CotaError("'config' debe ser un objeto para poder usar --set", EXIT_USAGE)
        for key, value in sets.items():
            _deep_set(config, key, value)
        data["config"] = config
    return data


def bind_key(data: dict, key: str, path_value: str, fill: bool) -> None:
    if key in data and data[key] is not None and str(data[key]) != path_value:
        raise CotaError(
            f"'{key}' del manifesto ({data[key]}) no coincide con el de la ruta ({path_value})",
            EXIT_USAGE,
        )
    if fill:
        data[key] = path_value


def _format_errors(e: ValidationError, action: str) -> str:
    missing, extra, other = [], [], []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"])
        if err["type"] == "missing":
            missing.append(loc)
        elif err["type"] == "extra_forbidden":
            extra.append(loc)
        else:
            msg = err["msg"].removeprefix("Value error, ")
            other.append(f"{loc}: {msg}")
    lines = []
    if missing:
        lines.append(f"faltan campos obligatorios para '{action}': {', '.join(missing)}")
        lines.append("(indícalos con flags o en el manifest)")
    if extra:
        lines.append(f"campos desconocidos para '{action}': {', '.join(extra)}")
    lines.extend(other)
    return "\n".join(lines)


def validate(model: type[BaseModel], data: dict[str, Any], action: str) -> dict[str, Any]:
    try:
        obj = model.model_validate(data)
    except ValidationError as e:
        raise CotaError(_format_errors(e, action), EXIT_USAGE)
    return obj.model_dump(exclude_unset=True, mode="json")


def require_changes(payload: dict) -> None:
    if not payload:
        raise CotaError("No hay ningún campo que modificar (usa flags o --manifest)", EXIT_USAGE)
