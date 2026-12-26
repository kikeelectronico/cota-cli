import os
import time
from dataclasses import dataclass
from typing import Any, Optional

import httpx
import typer

from domain import auth, config
from domain.api import build_client
from domain.errors import EXIT_AUTH, CotaError
from domain.output import render


@dataclass
class State:
    output: str = "table"
    verbose: bool = False
    _client: Optional[httpx.Client] = None

    def resolve(self) -> tuple[str, str]:
        """URL y token efectivos: flag > variable de entorno > sesión guardada."""
        config_data = config.load()
        url = config_data.get("url")
        if not url:
            raise CotaError(
                "No hay URL de API configurada. Ejecuta 'cota login --url <url>'.", EXIT_AUTH
            )
        url = str(url).rstrip("/")

        identity = config_data.get("username") or config_data.get("client_id")
        if not identity:
            raise CotaError("No hay sesión iniciada. Ejecuta 'cota login'.", EXIT_AUTH)
        token = auth.get_token(url, identity)
        if not token:
            raise CotaError(
                f"No hay token guardado para {identity}@{url}. Ejecuta 'cota login'.", EXIT_AUTH
            )
        exp = config_data.get("token_expires_at")
        if exp and config.epoch_seconds(exp) < time.time():
            raise CotaError(
                f"La sesión caducó el {config.format_ts(exp)}. Ejecuta 'cota login'.", EXIT_AUTH
            )
        return url, token

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            url, token = self.resolve()
            self._client = build_client(url, token, self.verbose)
        return self._client

    def show(self, data: Any, output: Any = None) -> None:
        format = output.value if output is not None else self.output
        render(data, format)


def state(context: typer.Context) -> State:
    return context.obj
