import uuid
from pathlib import Path
from typing import Annotated, Optional

import typer

from domain.errors import EXIT_USAGE, CotaError
from domain.output import OutputFormat

ManifestOpt = Annotated[
    Optional[Path],
    typer.Option(
        "-m", "--manifest", exists=True, dir_okay=False, readable=True,
        help="YAML con los datos de la operación. Los flags individuales lo pisan campo a campo.",
    ),
]
configOpt = Annotated[
    Optional[str],
    typer.Option("--config", help="Objeto 'config' en YAML/JSON inline, o @fichero.yaml."),
]
SetOpt = Annotated[
    Optional[list[str]],
    typer.Option("--set-config-key", help="Clave de 'config' (admite a.b.c): --set-config-key interval=60. Repetible."),
]
OutputOpt = Annotated[
    Optional[OutputFormat],
    typer.Option("-o", "--output", help="Formato de salida: table, json o yaml."),
]
YesOpt = Annotated[bool, typer.Option("-y", "--yes", help="No pedir confirmación.")]


def check_uuid(value: str, label: str = "id") -> str:
    try:
        uuid.UUID(value)
    except ValueError:
        raise CotaError(f"{label} no es un UUID válido: {value}", EXIT_USAGE)
    return value


def confirm(message: str, yes: bool) -> None:
    if not yes:
        typer.confirm(message, abort=True)
