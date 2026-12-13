from typing import Annotated, Optional

import typer

from domain import auth
from domain.api import handle, seg
from domain.manifest import bind_key, merge_data, require_changes, validate
from domain.models import UserCreateModel, UserPatchModel, UserUpdateModel
from domain.session import state
from domain.common import ManifestOpt, OutputOpt, YesOpt, confirm

app = typer.Typer(help="Gestión de usuarios.", no_args_is_help=True)

UserArg = Annotated[str, typer.Argument(help="Nombre de usuario.")]
UsernameOpt = Annotated[Optional[str], typer.Option("--username", help="Nombre de usuario.")]
NameOpt = Annotated[Optional[str], typer.Option("--name", help="Nombre completo.")]
PwStdinOpt = Annotated[
    bool, typer.Option("--password-stdin", help="Leer la contraseña de stdin (primera línea).")
]


def _resolve_password(data: dict, from_stdin: bool, prompt: bool, required: bool) -> None:
    if from_stdin:
        data["password"] = auth.read_password(True)
    elif prompt or (required and "password" not in data):
        data["password"] = auth.read_password(False, confirm=True, prompt="Contraseña del usuario")
    elif "password" in data:
        typer.secho(
            "Aviso: la contraseña viene en el manifest; es mejor usar --password-stdin o el prompt.",
            fg=typer.colors.YELLOW, err=True,
        )


@app.command("list")
def list_(context: typer.Context, output: OutputOpt = None):
    """Lista los usuarios."""
    context = state(context)
    context.show(handle(context.client.get("/users")), output)


@app.command("get")
def get(context: typer.Context, username: UserArg, output: OutputOpt = None):
    """Muestra un usuario."""
    context = state(context)
    context.show(handle(context.client.get(f"/users/{seg(username)}")), output)


@app.command("create")
def create(
    context: typer.Context,
    manifest: ManifestOpt = None,
    username: UsernameOpt = None,
    name: NameOpt = None,
    password_stdin: PwStdinOpt = False,
    output: OutputOpt = None,
):
    """Crea un usuario."""
    context = state(context)
    data = merge_data(manifest, {"username": username, "name": name})
    _resolve_password(data, password_stdin, prompt=False, required=True)
    payload = validate(UserCreateModel, data, "user create")
    context.show(handle(context.client.post("/users", json=payload)), output)


@app.command("update")
def update(
    context: typer.Context,
    username: UserArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    password_stdin: PwStdinOpt = False,
    output: OutputOpt = None,
):
    """Reemplaza un usuario."""
    context = state(context)
    data = merge_data(manifest, {"name": name})
    bind_key(data, "username", username, fill=True)
    _resolve_password(data, password_stdin, prompt=False, required=True)
    payload = validate(UserUpdateModel, data, "user update")
    context.show(handle(context.client.put(f"/users/{seg(username)}", json=payload)), output)


@app.command("patch")
def patch(
    context: typer.Context,
    username: UserArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    password_stdin: PwStdinOpt = False,
    prompt_password: Annotated[
        bool, typer.Option("--prompt-password", help="Pedir una contraseña nueva por prompt.")
    ] = False,
    output: OutputOpt = None,
):
    """Modifica parcialmente un usuario."""
    context = state(context)
    data = merge_data(manifest, {"name": name})
    bind_key(data, "username", username, fill=False)
    _resolve_password(data, password_stdin, prompt=prompt_password, required=False)
    payload = validate(UserPatchModel, data, "user patch")
    require_changes(payload)
    context.show(handle(context.client.patch(f"/users/{seg(username)}", json=payload)), output)


@app.command("delete")
def delete(context: typer.Context, username: UserArg, yes: YesOpt = False):
    """Elimina un usuario."""
    context = state(context)
    confirm(f"¿Eliminar el usuario {username}?", yes)
    handle(context.client.delete(f"/users/{seg(username)}"))
    typer.echo(f"Usuario {username} eliminado")
