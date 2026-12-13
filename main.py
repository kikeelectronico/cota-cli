import sys
from typing import Annotated, Optional

import httpx
import typer

from commands import channel, device, firmware, user, config
from domain.errors import EXIT_NETWORK, CotaError
from domain.output import OutputFormat
from domain.session import State

__version__ = "0.1.0"

app = typer.Typer(
    name="Cota CLI",
    help="CLI para interactuar con Cota",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)

app.add_typer(channel.app, name="channel")
app.add_typer(device.app, name="device")
app.add_typer(config.app, name="config")
app.add_typer(firmware.app, name="firmware")
app.add_typer(user.app, name="user")


def _version(value: bool) -> None:
    if value:
        typer.echo(f"Cota CLI {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    context: typer.Context,
    output: Annotated[
        Optional[OutputFormat], typer.Option("-o", "--output", help="Formato de salida. [table, json, yaml]")
    ] = None,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="")
    ] = False,
    version: Annotated[
        bool, typer.Option("--version", callback=_version, is_eager=True, help="Muestra la versión.")
    ] = False,
):
    context.obj = State(
        output=output.value if output else "table",
        verbose=verbose,
    )


def run() -> None:
    try:
        app()
    except CotaError as e:
        typer.secho(f"Error: {e.message}", fg=typer.colors.RED, err=True)
        sys.exit(e.code)
    except httpx.HTTPError as e:
        typer.secho(f"Error de red: {e}", fg=typer.colors.RED, err=True)
        sys.exit(EXIT_NETWORK)


if __name__ == "__main__":
    run()
