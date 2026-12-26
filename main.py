import sys
from typing import Annotated, Optional

import httpx
import typer

from commands import channel, device, firmware, user, service_account, config
from domain.errors import EXIT_NETWORK, CotaError
from domain.output import OutputFormat
from domain.session import State

__version__ = "0.1.0"


def _patch_bash_completion() -> None:
    """Keep completion values containing spaces as single Bash words."""
    try:
        # Typer 0.29 moved the shell classes out of typer._click.shell_completion.
        from typer._completion_classes import BashComplete
        source_template = r"""
%(complete_func)s() {
    local IFS=$'\n'
    mapfile -t COMPREPLY < <(
        env COMP_WORDS="${COMP_WORDS[*]}" \
            COMP_CWORD=$COMP_CWORD \
            %(autocomplete_var)s=complete_bash "$1"
    )
    return 0
}

complete -o nosort -F %(complete_func)s %(prog_name)s
""".strip()
    except ImportError:
        try:
            from typer._click.shell_completion import BashComplete
        except ImportError:
            return
        source_template = r"""
%(complete_func)s() {
    local IFS=$'\n'
    mapfile -t COMPREPLY < <(
        env COMP_WORDS="${COMP_WORDS[*]}" \
            COMP_CWORD=$COMP_CWORD \
            %(complete_var)s=complete "$1"
    )
    return 0
}

%(complete_func)s_setup() {
    complete -o nosort -F %(complete_func)s %(script_names)s
}

%(complete_func)s_setup
""".strip()
    BashComplete.source_template = source_template
    try:
        # `--show-completion` uses this template directly in newer Typer.
        import typer._completion_shared as completion_shared
    except ImportError:
        pass
    else:
        completion_shared.COMPLETION_SCRIPT_BASH = source_template
        completion_shared._completion_scripts["bash"] = source_template


_patch_bash_completion()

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
app.add_typer(service_account.app, name="service-account")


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
