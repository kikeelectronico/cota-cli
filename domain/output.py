"""Salida en tabla (Rich), JSON o YAML."""
import json
from enum import Enum
from typing import Any

import typer
import yaml
from rich.console import Console
from rich.table import Table
from rich.text import Text


class OutputFormat(str, Enum):
    table = "table"
    json = "json"
    yaml = "yaml"


def _cell(value: Any) -> Text:
    if value is None:
        return Text("-")
    if isinstance(value, bool):
        return Text("true" if value else "false")
    if isinstance(value, (dict, list)):
        return Text(json.dumps(value, ensure_ascii=False, separators=(",", ":")))
    return Text(str(value))


def _table(data: Any) -> None:
    console = Console()
    if isinstance(data, list):
        if not data:
            typer.echo("Sin resultados", err=True)
            return
        if all(isinstance(r, dict) for r in data):
            cols: list[str] = []
            for row in data:
                for k in row:
                    if k not in cols:
                        cols.append(k)
            table = Table(*cols, show_lines=False)
            for row in data:
                table.add_row(*[_cell(row.get(c)) for c in cols])
        else:
            table = Table("valor")
            for item in data:
                table.add_row(_cell(item))
        console.print(table)
    elif isinstance(data, dict):
        table = Table("Clave", "Valor", show_header=True)
        for key, value in data.items():
            table.add_row(Text(str(key)), _cell(value))
        console.print(table)
    else:
        typer.echo(str(data))


def render(data: Any, format: str) -> None:
    if data is None:
        return
    if format == "json":
        typer.echo(json.dumps(data, indent=2, ensure_ascii=False))
    elif format == "yaml":
        typer.echo(yaml.safe_dump(data, sort_keys=False, allow_unicode=True).rstrip())
    else:
        _table(data)
