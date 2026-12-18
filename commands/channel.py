from typing import Annotated, Optional

import typer

from domain.api import handle, seg
from domain.manifest import merge_data, parse_config, parse_sets, require_changes, validate
from domain.models import ChannelCreateModel, ChannelPatchModel, ChannelUpdateModel
from domain.session import state
from domain.common import configOpt, ManifestOpt, OutputOpt, SetOpt, YesOpt, check_uuid, confirm

app = typer.Typer(help="Gestión de canales.", no_args_is_help=True)

IdArg = Annotated[str, typer.Argument(help="UUID del canal.")]
NameOpt = Annotated[Optional[str], typer.Option("--name", help="Nombre del canal.")]
DescOpt = Annotated[Optional[str], typer.Option("--description", help="Descripción.")]
DeviceTypeOpt = Annotated[Optional[str], typer.Option("--device-type", help="Tipo de dispositivo.")]
FirmwareOpt = Annotated[Optional[str], typer.Option("--firmware", help="UUID del firmware asignado.")]


def _flags(name, description, device_type, firmware, config):
    return {
        "name": name,
        "description": description,
        "device_type": device_type,
        "firmware": firmware,
        "config": parse_config(config),
    }


@app.command("list")
def list_(context: typer.Context, output: OutputOpt = None):
    """Lista los canales."""
    context = state(context)
    context.show(handle(context.client.get("/channels")), output)


@app.command("get")
def get(context: typer.Context, channel_id: IdArg, output: OutputOpt = None):
    """Muestra un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    context.show(handle(context.client.get(f"/channels/{seg(channel_id)}")), output)


@app.command("create")
def create(
    context: typer.Context,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    description: DescOpt = None,
    device_type: DeviceTypeOpt = None,
    firmware: FirmwareOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Crea un canal."""
    context = state(context)
    data = merge_data(manifest, _flags(name, description, device_type, firmware, config), parse_sets(set_))
    payload = validate(ChannelCreateModel, data, "channel create")
    if payload.get("firmware") is not None:
        payload["firmware"] = check_uuid(payload["firmware"], "firmware")
    context.show(handle(context.client.post("/channels", json=payload)), output)


@app.command("update")
def update(
    context: typer.Context,
    channel_id: IdArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    description: DescOpt = None,
    device_type: DeviceTypeOpt = None,
    firmware: FirmwareOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Reemplaza un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    data = merge_data(manifest, _flags(name, description, device_type, firmware, config), parse_sets(set_))
    payload = validate(ChannelUpdateModel, data, "channel update")
    if payload.get("firmware") is not None:
        payload["firmware"] = check_uuid(payload["firmware"], "firmware")
    context.show(handle(context.client.put(f"/channels/{seg(channel_id)}", json=payload)), output)


@app.command("patch")
def patch(
    context: typer.Context,
    channel_id: IdArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    description: DescOpt = None,
    device_type: DeviceTypeOpt = None,
    firmware: FirmwareOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Modifica parcialmente un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    data = merge_data(manifest, _flags(name, description, device_type, firmware, config), parse_sets(set_))
    payload = validate(ChannelPatchModel, data, "channel patch")
    if payload.get("firmware") is not None:
        payload["firmware"] = check_uuid(payload["firmware"], "firmware")
    require_changes(payload)
    context.show(handle(context.client.patch(f"/channels/{seg(channel_id)}", json=payload)), output)


@app.command("delete")
def delete(context: typer.Context, channel_id: IdArg, yes: YesOpt = False):
    """Elimina un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    channel_data = handle(context.client.get(f"/channels/{seg(channel_id)}"))
    confirm(f"¿Eliminar el canal {channel_data["name"]}?", yes)
    handle(context.client.delete(f"/channels/{seg(channel_id)}"))
    typer.echo(f"Canal {channel_id} eliminado")
