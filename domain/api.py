from typing import Any, Optional
from urllib.parse import quote

import httpx
import typer

from domain.errors import (
    EXIT_AUTH, EXIT_ERROR, EXIT_NOT_FOUND, EXIT_USAGE, CotaError,
)


def seg(value: str) -> str:
    """Escapa un valor para usarlo como segmento de ruta."""
    return quote(value, safe="")


def build_client(url: str, token: Optional[str] = None, verbose: bool = False) -> httpx.Client:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    hooks: dict = {}
    if verbose:
        def log_request(request: httpx.Request) -> None:
            typer.echo(f"> {request.method} {request.url}", err=True)

        def log_response(response: httpx.Response) -> None:
            typer.echo(f"< {response.status_code} {response.reason_phrase}", err=True)

        hooks = {"request": [log_request], "response": [log_response]}
    return httpx.Client(base_url=url, headers=headers, timeout=30.0, event_hooks=hooks)


def _format_detail(detail: Any) -> str:
    if isinstance(detail, list):
        lines = []
        for item in detail:
            if isinstance(item, dict):
                loc = ".".join(str(x) for x in item.get("loc", []))
                msg = item.get("msg", "")
                lines.append(f"  - {loc}: {msg}" if loc else f"  - {msg}")
            else:
                lines.append(f"  - {item}")
        return "\n" + "\n".join(lines)
    return str(detail)


def api_error(response: httpx.Response) -> CotaError:
    detail = None
    try:
        body = response.json()
        if isinstance(body, dict):
            detail = body.get("detail")
    except ValueError:
        pass
    status = response.status_code
    suffix = f": {_format_detail(detail)}" if detail else ""
    if status in (401, 403):
        hint = "Ejecuta 'cota login' para iniciar sesión de nuevo."
        return CotaError(f"No autorizado (HTTP {status}){suffix}. {hint}", EXIT_AUTH)
    if status == 404:
        return CotaError(f"No encontrado (HTTP 404){suffix}", EXIT_NOT_FOUND)
    if status == 422:
        return CotaError(f"La API rechazó los datos (HTTP 422){suffix}", EXIT_USAGE)
    return CotaError(f"Error de la API (HTTP {status}){suffix}", EXIT_ERROR)


def handle(response: httpx.Response) -> Any:
    """Devuelve el JSON (o None si 204); lanza CotaError si la respuesta no es 2xx."""
    if not response.is_success:
        raise api_error(response)
    if response.status_code == 204 or not response.content:
        return None
    try:
        return response.json()
    except ValueError:
        return response.text
