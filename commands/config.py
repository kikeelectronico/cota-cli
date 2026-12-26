import os
import sys
import time
from typing import Annotated, Optional

import typer
import yaml

from domain import auth, config
from domain.api import handle, seg
from domain.errors import EXIT_AUTH, EXIT_USAGE, CotaError
from domain.session import state
from domain.common import OutputOpt

app = typer.Typer(help="Configuración de Cota CLI", no_args_is_help=True)

@app.command("login")
def login(
    context: typer.Context,
    url: Annotated[Optional[str], typer.Option("--url", help="URL base de la API.")] = None,
    username: Annotated[Optional[str], typer.Option("-u", "--username", help="Usuario.")] = None,
    client_id: Annotated[Optional[str], typer.Option("--client-id", help="Client ID de una cuenta de servicio.")] = None,
    client_secret_stdin: Annotated[
        bool, typer.Option("--client-secret-stdin", help="Leer el client secret de stdin.")
    ] = False,
):
    """Inicia sesión: guarda la URL en config.yaml y el token en el keyring."""
    config_yaml = config.load()

    url = url or config_yaml.get("url")
    if not url:
        url = typer.prompt("URL de la API")
    url = str(url).strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise CotaError("La URL debe empezar por http:// o https://", EXIT_USAGE)

    if username and client_id:
        raise CotaError("Usa --username o --client-id, no ambos", EXIT_USAGE)

    if client_id is not None:
        username = None
    elif username is not None:
        client_id = None
    else:
        client_id = config_yaml.get("client_id")
        username = config_yaml.get("username")
    if client_id and username:
        raise CotaError("La sesión guardada mezcla usuario y cuenta de servicio; indica una credencial explícita", EXIT_USAGE)

    if client_id:
        if client_secret_stdin:
            client_secret = sys.stdin.readline().rstrip("\r\n")
            if not client_secret:
                raise CotaError("El client secret leído de stdin está vacío", EXIT_USAGE)
        else:
            client_secret = typer.prompt("Client secret", hide_input=True, confirmation_prompt=False)
        token = auth.request_service_account_token(url, client_id, client_secret)
        identity = client_id
        expires_at = time.time() + token["expires_in"]
        config_yaml.update({
            "url": url,
            "client_id": client_id,
            "auth_type": "service_account",
            "token_expires_at": expires_at,
        })
        config_yaml.pop("username", None)
    else:
        if not username:
            username = typer.prompt("Usuario")
        password = typer.prompt("Contraseña", hide_input=True, confirmation_prompt=False)
        token = auth.request_token(url, username, password)
        identity = username
        expires_at = token["expires_at"]
        config_yaml.update({
            "url": url,
            "username": username,
            "auth_type": "user",
            "token_expires_at": expires_at,
        })
        config_yaml.pop("client_id", None)

    auth.store_token(url, identity, token["access_token"])
    config.save(config_yaml)
    typer.echo(
        f"Sesión iniciada como {identity} en {url} "
        f"(caduca {config.format_ts(expires_at)})"
    )


@app.command("logout")
def logout(context: typer.Context):
    """Cierra sesión."""
    config_yaml = config.load()

    url = config_yaml.get("url")
    identity = config_yaml.get("username") or config_yaml.get("client_id")
    if url and identity:
        auth.delete_token(url, identity)
    
    config_yaml.pop("token_expires_at", None)
    config_yaml.pop("auth_type", None)
    config.save(config_yaml)
    typer.echo("Sesión cerrada")


@app.command("whoami")
def whoami(
    context: typer.Context,
    output: OutputOpt = None,
):
    """Muestra la sesión guardada."""
    context = state(context)
    config_yaml = config.load()

    url = config_yaml.get("url")
    username = config_yaml.get("username")
    client_id = config_yaml.get("client_id")
    info: dict = {"url": url, "username": username, "client_id": client_id}
    exp = config_yaml.get("token_expires_at")
    if exp:
        info["token_expires_at"] = config.format_ts(exp)
        info["expired"] = config.epoch_seconds(exp) < time.time()
    
    context.show(info, output)


@app.command("show")
def config_show():
    """Muestra el contenido de config.yaml."""
    config_yaml = config.load()
    typer.echo(yaml.safe_dump(config_yaml, sort_keys=False, allow_unicode=True).rstrip() if config_yaml else "{}")


@app.command("path")
def config_path():
    """Muestra la ruta de config.yaml."""
    typer.echo(str(config.config_path()))
