from typing import Annotated, Optional

import typer

from domain.api import handle, seg
from domain.common import ManifestOpt, OutputOpt, YesOpt, confirm
from domain.manifest import merge_data, require_changes, validate
from domain.models import (
    ServiceAccountCreateModel,
    ServiceAccountPatchModel,
    ServiceAccountUpdateModel,
)
from domain.session import state

app = typer.Typer(help="Gestión de cuentas de servicio.", no_args_is_help=True)

ClientIdArg = Annotated[str, typer.Argument(help="Client ID de la cuenta de servicio.")]
NameOpt = Annotated[Optional[str], typer.Option("--name", help="Nombre descriptivo.")]


@app.command("list")
def list_(context: typer.Context, output: OutputOpt = None):
    """Lista las cuentas de servicio."""
    context = state(context)
    context.show(handle(context.client.get("/service-accounts")), output)


@app.command("get")
def get(context: typer.Context, client_id: ClientIdArg, output: OutputOpt = None):
    """Muestra una cuenta de servicio."""
    context = state(context)
    context.show(handle(context.client.get(f"/service-accounts/{seg(client_id)}")), output)


@app.command("create")
def create(
    context: typer.Context,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    output: OutputOpt = None,
):
    """Crea una cuenta de servicio y muestra su client secret inicial."""
    context = state(context)
    data = merge_data(manifest, {"name": name})
    payload = validate(ServiceAccountCreateModel, data, "service-account create")
    context.show(handle(context.client.post("/service-accounts", json=payload)), output)


@app.command("update")
def update(
    context: typer.Context,
    client_id: ClientIdArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    output: OutputOpt = None,
):
    """Reemplaza una cuenta de servicio."""
    context = state(context)
    data = merge_data(manifest, {"name": name})
    payload = validate(ServiceAccountUpdateModel, data, "service-account update")
    context.show(handle(context.client.put(f"/service-accounts/{seg(client_id)}", json=payload)), output)


@app.command("patch")
def patch(
    context: typer.Context,
    client_id: ClientIdArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    output: OutputOpt = None,
):
    """Modifica parcialmente una cuenta de servicio."""
    context = state(context)
    data = merge_data(manifest, {"name": name})
    payload = validate(ServiceAccountPatchModel, data, "service-account patch")
    require_changes(payload)
    context.show(handle(context.client.patch(f"/service-accounts/{seg(client_id)}", json=payload)), output)


@app.command("delete")
def delete(context: typer.Context, client_id: ClientIdArg, yes: YesOpt = False):
    """Elimina una cuenta de servicio."""
    context = state(context)
    confirm(f"¿Eliminar la cuenta de servicio {client_id}?", yes)
    handle(context.client.delete(f"/service-accounts/{seg(client_id)}"))
    typer.echo(f"Cuenta de servicio {client_id} eliminada")
