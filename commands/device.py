import hashlib
import os
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.progress import (
    BarColumn, DownloadColumn, Progress, TextColumn, TimeRemainingColumn, TransferSpeedColumn,
)

from domain.api import api_error, handle, seg
from domain.errors import EXIT_INTEGRITY, EXIT_USAGE, CotaError
from domain.manifest import merge_data, parse_config, parse_sets, require_changes, validate
from domain.models import DeviceModel, DevicePatchModel, DeviceUpdateModel
from domain.session import state
from domain.common import configOpt, ManifestOpt, OutputOpt, SetOpt
from domain.resources import complete_channels, complete_devices, resolve_channel, resolve_device

app = typer.Typer(help="Gestión de dispositivos.", no_args_is_help=True)
ota_app = typer.Typer(help="Consultas OTA de un dispositivo.", no_args_is_help=True)
app.add_typer(ota_app, name="ota")

SnArg = Annotated[
    str,
    typer.Argument(
        help="Nombre o número de serie del dispositivo.",
        shell_complete=complete_devices,
    ),
]
NameOpt = Annotated[Optional[str], typer.Option("--name", help="Nombre del dispositivo.")]
SnOpt = Annotated[Optional[str], typer.Option("--sn", help="Número de serie.")]
ChannelOpt = Annotated[
    Optional[str],
    typer.Option(
        "--channel",
        help="UUID o nombre del canal del dispositivo.",
        shell_complete=complete_channels,
    ),
]
FirmwareOpt = Annotated[
    Optional[str],
    typer.Option(
        "--firmware", "--firmware-version", "--firmware_version",
        help="Versión de firmware.",
    ),
]
PublicKeyOpt = Annotated[
    Optional[str],
    typer.Option(
        "--public-key",
        help="Clave pública RSA PEM o @fichero.pem.",
    ),
]


@app.command("list")
def list_(context: typer.Context, output: OutputOpt = None):
    """Lista los dispositivos."""
    context = state(context)
    context.show(handle(context.client.get("/devices")), output)


@app.command("get")
def get(context: typer.Context, sn: SnArg, output: OutputOpt = None):
    """Muestra un dispositivo."""
    context = state(context)
    sn = resolve_device(context.client, sn)
    context.show(handle(context.client.get(f"/devices/{seg(sn)}")), output)


@app.command("create")
def create(
    context: typer.Context,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    sn: SnOpt = None,
    channel: ChannelOpt = None,
    firmware_version: FirmwareOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Crea un dispositivo."""
    context = state(context)
    data = merge_data(
        manifest,
        {"name": name, "sn": sn, "channel": channel, "firmware_version": firmware_version,
         "config": parse_config(config)},
        parse_sets(set_),
    )
    if data.get("channel") is not None:
        data["channel"] = resolve_channel(context.client, data["channel"])
    payload = validate(DeviceModel, data, "device create")
    context.show(handle(context.client.post("/devices", json=payload)), output)


@app.command("update")
def update(
    context: typer.Context,
    sn: SnArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    channel: ChannelOpt = None,
    firmware_version: FirmwareOpt = None,
    config: configOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Reemplaza un dispositivo."""
    context = state(context)
    sn = resolve_device(context.client, sn)
    data = merge_data(
        manifest,
        {"name": name, "channel": channel, "firmware_version": firmware_version,
         "config": parse_config(config)},
        parse_sets(set_),
    )
    if data.get("channel") is not None:
        data["channel"] = resolve_channel(context.client, data["channel"])
    payload = validate(DeviceUpdateModel, data, "device update")
    context.show(handle(context.client.put(f"/devices/{seg(sn)}", json=payload)), output)


@app.command("patch")
def patch(
    context: typer.Context,
    sn: SnArg,
    manifest: ManifestOpt = None,
    name: NameOpt = None,
    channel: ChannelOpt = None,
    firmware_version: FirmwareOpt = None,
    config: configOpt = None,
    public_key: PublicKeyOpt = None,
    set_: SetOpt = None,
    output: OutputOpt = None,
):
    """Modifica parcialmente un dispositivo."""
    context = state(context)
    sn = resolve_device(context.client, sn)
    if public_key is not None and public_key.startswith("@"):
        try:
            public_key = Path(public_key[1:]).read_text()
        except OSError as e:
            raise CotaError(f"No se pudo leer la clave pública: {e}", EXIT_USAGE)

    data = merge_data(
        manifest,
        {"name": name, "channel": channel, "firmware_version": firmware_version,
         "public_key": public_key,
         "config": parse_config(config)},
        parse_sets(set_),
    )
    if data.get("channel") is not None:
        data["channel"] = resolve_channel(context.client, data["channel"])
    payload = validate(DevicePatchModel, data, "device patch")
    require_changes(payload)
    context.show(handle(context.client.patch(f"/devices/{seg(sn)}", json=payload)), output)


# ---------------------------------------------------------------- OTA

@ota_app.command("firmware")
def ota_firmware(context: typer.Context, sn: SnArg, output: OutputOpt = None):
    """Comprueba si hay una actualización de firmware disponible."""
    context = state(context)
    sn = resolve_device(context.client, sn)
    context.show(handle(context.client.get(f"/devices/{seg(sn)}/ota/firmwares")), output)


@ota_app.command("config")
def ota_config(context: typer.Context, sn: SnArg, output: OutputOpt = None):
    """Muestra la configuración que recibiría el dispositivo."""
    context = state(context)
    sn = resolve_device(context.client, sn)
    context.show(handle(context.client.get(f"/devices/{seg(sn)}/ota/config")), output)
