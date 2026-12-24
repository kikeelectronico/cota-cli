import hashlib
import re
from pathlib import Path
from typing import Annotated, Optional

import typer

from domain.api import handle, seg
from domain.errors import EXIT_INTEGRITY, EXIT_USAGE, CotaError
from domain.manifest import merge_data, validate
from domain.models import FirmwareCreateModel, FirmwareReleaseUploadModel
from domain.session import state
from domain.common import ManifestOpt, OutputOpt, YesOpt, check_uuid, confirm
from domain.resources import complete_firmwares, resolve_firmware

app = typer.Typer(help="Gestión de firmwares.", no_args_is_help=True)
release_app = typer.Typer(help="Gestión de releases.", no_args_is_help=True)
app.add_typer(release_app, name="release")

FwArg = Annotated[
    str,
    typer.Argument(help="UUID o nombre del firmware lógico.", shell_complete=complete_firmwares),
]
VersionArg = Annotated[str, typer.Argument(help="Código de versión de la release.")]
BinArg = Annotated[Optional[Path], typer.Argument(dir_okay=False, help="Ruta del binario.")]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_filename(response, fallback: str) -> str:
    content_disposition = response.headers.get("content-disposition", "")
    match = re.search(r'filename="([^"]+)"|filename=([^;]+)', content_disposition)
    if not match:
        return fallback
    return Path(match.group(1) or match.group(2).strip()).name


@app.command("list")
def list_(context: typer.Context, output: OutputOpt = None):
    """Lista los firmwares lógicos."""
    context = state(context)
    context.show(handle(context.client.get("/firmwares")), output)


@app.command("get")
def get(context: typer.Context, firmware_id: FwArg, output: OutputOpt = None):
    """Muestra un firmware lógico."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    context.show(handle(context.client.get(f"/firmwares/{seg(firmware_id)}")), output)


@app.command("create")
def create(
    context: typer.Context,
    manifest: ManifestOpt = None,
    name: Annotated[Optional[str], typer.Option("--name", help="Nombre humano.")] = None,
    device_type: Annotated[Optional[str], typer.Option("--device-type", help="Tipo de dispositivo.")] = None,
    output: OutputOpt = None,
):
    """Crea un firmware lógico."""
    context = state(context)
    data = merge_data(
        manifest,
        {"name": name, "device_type": device_type},
    )
    payload = validate(FirmwareCreateModel, data, "firmware create")
    context.show(handle(context.client.post("/firmwares", json=payload)), output)


@app.command("delete")
def delete(context: typer.Context, firmware_id: FwArg, yes: YesOpt = False):
    """Elimina un firmware lógico sin releases."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    confirm(f"¿Eliminar el firmware {firmware_id}?", yes)
    handle(context.client.delete(f"/firmwares/{seg(firmware_id)}"))
    typer.echo(f"Firmware {firmware_id} eliminado")


@release_app.command("list")
def release_list(context: typer.Context, firmware_id: FwArg, output: OutputOpt = None):
    """Lista las releases de un firmware."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    context.show(handle(context.client.get(f"/firmwares/{seg(firmware_id)}/releases")), output)


@release_app.command("get")
def release_get(
    context: typer.Context,
    firmware_id: FwArg,
    version_code: VersionArg,
    output: OutputOpt = None,
):
    """Muestra una release."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    context.show(
        handle(context.client.get(
            f"/firmwares/{seg(firmware_id)}/releases/{seg(version_code)}"
        )),
        output,
    )


@release_app.command("create")
def release_create(
    context: typer.Context,
    firmware_id: FwArg,
    bin_file: Annotated[Optional[Path], typer.Argument(dir_okay=False)] = None,
    manifest: ManifestOpt = None,
    version_code: Annotated[Optional[str], typer.Option("--version-code")] = None,
    checksum: Annotated[Optional[str], typer.Option("--checksum-sha256")] = None,
    output: OutputOpt = None,
):
    """Publica una release con su binario."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    data = merge_data(
        manifest,
        {
            "version_code": version_code,
            "checksum_sha256": checksum,
            "bin": str(bin_file) if bin_file else None,
        },
        path_fields=("bin",),
    )
    payload = validate(FirmwareReleaseUploadModel, data, "firmware release create")
    path = Path(payload["bin"])
    if not path.is_file():
        raise CotaError(f"No existe el fichero de firmware: {path}", EXIT_USAGE)

    checksum_computed = _sha256_file(path)
    checksum_given = payload.get("checksum_sha256")
    if checksum_given and checksum_given.lower() != checksum_computed:
        raise CotaError(
            f"El checksum indicado no coincide con el del fichero.\n"
            f"  indicado:  {checksum_given}\n  calculado: {checksum_computed}",
            EXIT_INTEGRITY,
        )

    typer.echo(f"Subiendo {path.name} ({path.stat().st_size} bytes)…", err=True)
    with path.open("rb") as file:
        response = context.client.post(
            f"/firmwares/{seg(firmware_id)}/releases",
            data={
                "version_code": payload["version_code"],
                "checksum_sha256": checksum_computed,
            },
            files={"bin": (path.name, file, "application/octet-stream")},
            timeout=300.0,
        )
    context.show(handle(response), output)


@release_app.command("download")
def release_download(
    context: typer.Context,
    firmware_id: FwArg,
    version_code: VersionArg,
    bin_file: BinArg = None,
):
    """Descarga el binario de una release."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    response = context.client.get(
        f"/firmwares/{seg(firmware_id)}/releases/{seg(version_code)}/bin",
        timeout=300.0,
    )
    if not response.is_success:
        handle(response)
    path = bin_file or Path(_download_filename(response, f"{version_code}.bin"))
    path.write_bytes(response.content)
    typer.echo(f"Release descargada en {path}")


@release_app.command("delete")
def release_delete(
    context: typer.Context,
    firmware_id: FwArg,
    version_code: VersionArg,
    yes: YesOpt = False,
):
    """Elimina una release no asignada a un canal."""
    context = state(context)
    firmware_id = check_uuid(resolve_firmware(context.client, firmware_id), "firmware_id")
    confirm(f"¿Eliminar la release {version_code}?", yes)
    handle(context.client.delete(
        f"/firmwares/{seg(firmware_id)}/releases/{seg(version_code)}"
    ))
    typer.echo(f"Release {version_code} eliminada")
