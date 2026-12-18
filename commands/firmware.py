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

app = typer.Typer(help="Gestión de firmwares.", no_args_is_help=True)

FwArg = Annotated[str, typer.Argument(help="UUID del firmware.")]
BinArg = Annotated[Optional[Path], typer.Argument(dir_okay=False, help="Ruta de descarga.")]


def _sha256_file(path: Path) -> str:
    hash = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hash.update(chunk)
    return hash.hexdigest()


@app.command("get")
def get(context: typer.Context, firmware_id: FwArg, output: OutputOpt = None):
    """Muestra los datos de un firmware."""
    context = state(context)
    firmware_id = check_uuid(firmware_id, "firmware_id")
    context.show(handle(context.client.get(f"/firmwares/{seg(firmware_id)}")), output)


@app.command("list")
def list_(context: typer.Context, output: OutputOpt = None):
    """Lista los firmwares."""
    context = state(context)
    context.show(handle(context.client.get("/firmwares")), output)


@app.command("download")
def download(context: typer.Context, firmware_id: FwArg, bin_file: BinArg = None):
    """Descarga el binario de un firmware."""
    context = state(context)
    firmware_id = check_uuid(firmware_id, "firmware_id")
    path = bin_file or Path(firmware_id)
    response = context.client.get(f"/firmwares/{seg(firmware_id)}/bin", timeout=300.0)
    if not response.is_success:
        handle(response)
    path.write_bytes(response.content)
    typer.echo(f"Firmware descargado en {path}")


@app.command("create")
def upload(
    context: typer.Context,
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
    """Crea un firmware independiente de los canales."""
    context = state(context)
    data = merge_data(
        manifest,
        {"device_type": device_type, "version_code": version_code,
         "checksum_sha256": checksum, "bin": str(bin_file) if bin_file else None},
        path_fields=("bin",),
    )
    payload = validate(FirmwareUploadModel, data, "firmware create")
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
            "/firmwares",
            data=form,
            files={"bin": (path.name, fh, "application/octet-stream")},
            timeout=300.0,
        )
    context.show(handle(resp), output)


@app.command("delete")
def delete(context: typer.Context, firmware_id: FwArg, yes: YesOpt = False):
    """Elimina un firmware que no esté asignado a ningún canal."""
    context = state(context)
    firmware_id = check_uuid(firmware_id, "firmware_id")
    confirm(f"¿Eliminar el firmware {firmware_id}?", yes)
    handle(context.client.delete(f"/firmwares/{seg(firmware_id)}"))
    typer.echo(f"Firmware {firmware_id} eliminado")
