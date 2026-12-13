import hashlib
from pathlib import Path
from typing import Annotated, Optional

import typer

from domain.api import handle, seg
from domain.errors import EXIT_INTEGRITY, EXIT_USAGE, CotaError
from domain.manifest import merge_data, validate
from domain.models import FirmwareUploadModel
from domain.session import state
from domain.common import ManifestOpt, OutputOpt, YesOpt, check_uuid, confirm

app = typer.Typer(help="Gestión de firmwares de un canal.", no_args_is_help=True)

ChannelArg = Annotated[str, typer.Argument(help="UUID del canal.")]
FwArg = Annotated[str, typer.Argument(help="UUID del firmware.")]


def _sha256_file(path: Path) -> str:
    hash = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hash.update(chunk)
    return hash.hexdigest()


@app.command("list")
def list_(context: typer.Context, channel_id: ChannelArg, output: OutputOpt = None):
    """Lista los firmwares de un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    channel = handle(context.client.get(f"/channels/{seg(channel_id)}")) or {}
    items = [
        handle(context.client.get(f"/channels/{seg(channel_id)}/firmwares/{seg(fid)}"))
        for fid in channel.get("firmwares", [])
    ]
    context.show(items, output)


@app.command("get")
def get(context: typer.Context, channel_id: ChannelArg, firmware_id: FwArg, output: OutputOpt = None):
    """Muestra un firmware."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    firmware_id = check_uuid(firmware_id, "firmware_id")
    context.show(handle(context.client.get(f"/channels/{seg(channel_id)}/firmwares/{seg(firmware_id)}")), output)


@app.command("upload")
def upload(
    context: typer.Context,
    channel_id: ChannelArg,
    bin_file: Annotated[
        Optional[Path],
        typer.Argument(dir_okay=False, help="Fichero .bin (o 'bin' en el manifest)."),
    ] = None,
    manifest: ManifestOpt = None,
    device_type: Annotated[Optional[str], typer.Option("--device-type", help="Tipo de dispositivo.")] = None,
    version_code: Annotated[Optional[str], typer.Option("--version-code", help="Versión del firmware.")] = None,
    checksum: Annotated[
        Optional[str],
        typer.Option("--checksum-sha256", help="SHA-256 esperado (si falta, se calcula)."),
    ] = None,
    output: OutputOpt = None,
):
    """Sube un firmware a un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    data = merge_data(
        manifest,
        {"device_type": device_type, "version_code": version_code,
         "checksum_sha256": checksum, "bin": str(bin_file) if bin_file else None},
        path_fields=("bin",),
    )
    payload = validate(FirmwareUploadModel, data, "firmware upload")
    path = Path(payload["bin"])
    if not path.is_file():
        raise CotaError(f"No existe el fichero de firmware: {path}", EXIT_USAGE)

    hash_computed = _sha256_file(path)
    hash_given = payload.get("checksum_sha256")
    if hash_given and hash_given.lower() != hash_computed:
        raise CotaError(
            f"El checksum indicado no coincide con el del fichero.\n"
            f"  indicado:  {hash_given}\n  calculado: {hash_computed}",
            EXIT_INTEGRITY,
        )

    form = {
        "device_type": payload["device_type"],
        "version_code": payload["version_code"],
        "checksum_sha256": hash_computed,
    }
    typer.echo(f"Subiendo {path.name} ({path.stat().st_size} bytes)…", err=True)
    with path.open("rb") as fh:
        resp = context.client.post(
            f"/channels/{seg(channel_id)}/firmwares",
            data=form,
            files={"bin": (path.name, fh, "application/octet-stream")},
            timeout=300.0,
        )
    context.show(handle(resp), output)


@app.command("delete")
def delete(context: typer.Context, channel_id: ChannelArg, firmware_id: FwArg, yes: YesOpt = False):
    """Elimina un firmware de un canal."""
    context = state(context)
    channel_id = check_uuid(channel_id, "channel_id")
    firmware_id = check_uuid(firmware_id, "firmware_id")
    confirm(f"¿Eliminar el firmware {firmware_id} del canal {channel_id}?", yes)
    handle(context.client.delete(f"/channels/{seg(channel_id)}/firmwares/{seg(firmware_id)}"))
    typer.echo(f"Firmware {firmware_id} eliminado")
