import os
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
):
    """Inicia sesión: guarda la URL en config.yaml y el token en el keyring."""
    config_yaml = config.load()

    url = url or config_yaml.get("url")
    if not url:
        url = typer.prompt("URL de la API")
    url = str(url).strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise CotaError("La URL debe empezar por http:// o https://", EXIT_USAGE)

    username = username or config_yaml.get("username")
    if not username:
        username = typer.prompt("Usuario")

    password = typer.prompt("Contraseña", hide_input=True, confirmation_prompt=False)
    token = auth.request_token(url, username, password)

    auth.store_token(url, username, token["access_token"])
    config_yaml.update({"url": url, "username": username, "token_expires_at": token["expires_at"]})
    config.save(config_yaml)
    typer.echo(
        f"Sesión iniciada como {username} en {url} "
        f"(caduca {config.format_ts(token['expires_at'])})"
    )


@app.command("logout")
def logout(context: typer.Context):
    """Cierra sesión."""
    config_yaml = config.load()

    url = config_yaml.get("url")
    username = config_yaml.get("username")
    if url and username:
        auth.delete_token(url, username)
    
    config_yaml.pop("token_expires_at", None)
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
    info: dict = {"url": url, "username": username}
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
