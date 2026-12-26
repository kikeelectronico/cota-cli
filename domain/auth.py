import sys
from typing import Optional

import httpx
import keyring
from keyring.errors import KeyringError, PasswordDeleteError
import typer

from domain.api import handle
from domain.errors import EXIT_AUTH, EXIT_USAGE, CotaError

SERVICE = "cota"


def _key(url: str, username: str) -> str:
    return f"{url.rstrip('/')}|{username}"


def _keyring_error(e: Exception) -> CotaError:
    return CotaError(
        f"No se pudo acceder al keyring del sistema ({type(e).__name__}).\n"
        "En servidores/contenedores sin Secret Service instala y arranca un backend "
        "(p. ej. gnome-keyring + dbus).",
        EXIT_AUTH,
    )


def store_token(url: str, username: str, token: str) -> None:
    try:
        keyring.set_password(SERVICE, _key(url, username), token)
    except KeyringError as e:
        raise _keyring_error(e)


def get_token(url: str, username: str) -> Optional[str]:
    try:
        return keyring.get_password(SERVICE, _key(url, username))
    except KeyringError as e:
        raise _keyring_error(e)


def delete_token(url: str, username: str) -> None:
    try:
        keyring.delete_password(SERVICE, _key(url, username))
    except PasswordDeleteError:
        pass
    except KeyringError as e:
        raise _keyring_error(e)


def request_token(url: str, username: str, password: str) -> dict:
    response = httpx.post(
        f"{url.rstrip('/')}/users/auth/token",
        json={"username": username, "password": password},
        timeout=15.0,
    )
    if response.status_code in (401, 403):
        raise CotaError("Usuario o contraseña incorrectos", EXIT_AUTH)
    return handle(response)


def request_service_account_token(url: str, client_id: str, client_secret: str) -> dict:
    response = httpx.post(
        f"{url.rstrip('/')}/service-accounts/oauth/token",
        data={"grant_type": "client_credentials"},
        auth=(client_id, client_secret),
        timeout=15.0,
    )
    if response.status_code in (401, 403):
        raise CotaError("Client ID o client secret incorrectos", EXIT_AUTH)
    return handle(response)
