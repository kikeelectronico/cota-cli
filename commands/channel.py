from typing import Annotated, Optional

import typer

from domain.api import handle, seg
from domain.manifest import merge_data, parse_config, parse_sets, require_changes, validate
from domain.models import ChannelCreateModel, ChannelPatchModel, ChannelUpdateModel
from domain.session import state
from domain.common import configOpt, ManifestOpt, OutputOpt, SetOpt, YesOpt, check_uuid, confirm
from domain.resources import complete_channels, complete_firmwares, resolve_channel, resolve_firmware

app = typer.Typer(help="Gestión de canales.", no_args_is_help=True)

IdArg = Annotated[
    str,
    typer.Argument(help="UUID o nombre del canal.", shell_complete=complete_channels),
]
NameOpt = Annotated[Optional[str], typer.Option("--name", help="Nombre del canal.")]
DescOpt = Annotated[Optional[str], typer.Option("--description", help="Descripción.")]
DeviceTypeOpt = Annotated[Optional[str], typer.Option("--device-type", help="Tipo de dispositivo.")]
FirmwareIdOpt = Annotated[
    Optional[str],
    typer.Option(
        "--firmware-id", "--firmware",
        help="UUID o nombre del firmware lógico.",
        shell_complete=complete_firmwares,
    ),
]
FirmwareReleaseCodeOpt = Annotated[Optional[str], typer.Option("--firmware-release-code", "--firmware-version-code", help="Código de la release asignada.")]


def _flags(name, description, device_type, firmware_id, firmware_release_code, config):
    return {
        "name": name,
        "description": description,
        "device_type": device_type,
        "firmware_id": firmware_id,
        "firmware_release_code": firmware_release_code,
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
    channel_id = check_uuid(resolve_channel(context.client, channel_id), "channel_id")
    context.show(handle(context.client.get(f"/channels/{seg(channel_id)}")), output)


@app.command("create")
def create(
    context: typer.Context,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    description: DescOpt = None,
    device_type: DeviceTypeOpt = None,
    firmware_id: FirmwareIdOpt = None,
    firmware_release_code: FirmwareReleaseCodeOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Crea un canal."""
    context = state(context)
    data = merge_data(manifest, _flags(name, description, device_type, firmware_id, firmware_release_code, config), parse_sets(set_))
    payload = validate(ChannelCreateModel, data, "channel create")
    if payload.get("firmware_id") is not None:
        payload["firmware_id"] = check_uuid(
            resolve_firmware(context.client, payload["firmware_id"]),
            "firmware_id",
        )
    context.show(handle(context.client.post("/channels", json=payload)), output)


@app.command("update")
def update(
    context: typer.Context,
    channel_id: IdArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    description: DescOpt = None,
    device_type: DeviceTypeOpt = None,
    firmware_id: FirmwareIdOpt = None,
    firmware_release_code: FirmwareReleaseCodeOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Reemplaza un canal."""
    context = state(context)
    channel_id = check_uuid(resolve_channel(context.client, channel_id), "channel_id")
    data = merge_data(manifest, _flags(name, description, device_type, firmware_id, firmware_release_code, config), parse_sets(set_))
    payload = validate(ChannelUpdateModel, data, "channel update")
    if payload.get("firmware_id") is not None:
        payload["firmware_id"] = check_uuid(
            resolve_firmware(context.client, payload["firmware_id"]),
            "firmware_id",
        )
    context.show(handle(context.client.put(f"/channels/{seg(channel_id)}", json=payload)), output)


@app.command("patch")
def patch(
    context: typer.Context,
    channel_id: IdArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    description: DescOpt = None,
    device_type: DeviceTypeOpt = None,
    firmware_id: FirmwareIdOpt = None,
    firmware_release_code: FirmwareReleaseCodeOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Modifica parcialmente un canal."""
    context = state(context)
    channel_id = check_uuid(resolve_channel(context.client, channel_id), "channel_id")
    data = merge_data(manifest, _flags(name, description, device_type, firmware_id, firmware_release_code, config), parse_sets(set_))
    payload = validate(ChannelPatchModel, data, "channel patch")
    if payload.get("firmware_id") is not None:
        payload["firmware_id"] = check_uuid(
            resolve_firmware(context.client, payload["firmware_id"]),
            "firmware_id",
        )
    require_changes(payload)
    context.show(handle(context.client.patch(f"/channels/{seg(channel_id)}", json=payload)), output)


@app.command("delete")
def delete(context: typer.Context, channel_id: IdArg, yes: YesOpt = False):
    """Elimina un canal."""
    context = state(context)
    channel_id = check_uuid(resolve_channel(context.client, channel_id), "channel_id")
    channel_data = handle(context.client.get(f"/channels/{seg(channel_id)}"))
    confirm(f"¿Eliminar el canal {channel_data["name"]}?", yes)
    handle(context.client.delete(f"/channels/{seg(channel_id)}"))
    typer.echo(f"Canal {channel_id} eliminado")
