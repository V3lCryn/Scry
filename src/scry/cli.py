from __future__ import annotations

import asyncio
from pathlib import Path

import typer
from rich.console import Console

from . import __version__
from .banner import print_banner
from .engine import ScanEngine
from .phone import InvalidPhoneNumber, parse_phone
from .plugins import load_scanners
from .reporting import print_terminal, write_json

app = typer.Typer(help="Scry: passive, plugin-based public OSINT.", no_args_is_help=True)
console = Console(stderr=True)


def _engine(search: bool = False, max_results: int = 8) -> ScanEngine:
    include_optional = {"public_web"} if search else set()
    scanner_kwargs = {
        "public_web": {
            "max_results": max_results,
        }
    }

    scanners = load_scanners(
        include_optional=include_optional,
        scanner_kwargs=scanner_kwargs,
    )

    return ScanEngine(
        scanners,
        timeout=45.0 if search else 15.0,
    )


@app.command()
def scan(
    target: str = typer.Argument(..., help="Phone number to inspect."),
    region: str | None = typer.Option(None, "--region", "-r", help="Default ISO region, e.g. AU."),
    json_out: Path | None = typer.Option(None, "--json", help="Write the report to JSON."),
    search: bool = typer.Option(False, "--search", help="Search and verify publicly indexed web references."),
    max_results: int = typer.Option(8, "--max-results", min=1, max=25, help="Maximum unique public search results to verify."),
) -> None:
    """Inspect phone metadata and optionally verify public web references."""
    try:
        parsed = parse_phone(target, region.upper() if region else None)
    except InvalidPhoneNumber as exc:
        console.print(f"[red]Invalid phone number:[/red] {exc}")
        raise typer.Exit(code=2) from exc

    engine = _engine(search=search, max_results=max_results)
    print_banner(Console(), plugin_count=len(engine.scanners))
    report = asyncio.run(engine.scan(parsed))
    print_terminal(report)
    if json_out:
        write_json(report, json_out)
        console.print(f"[green]JSON written:[/green] {json_out}")


@app.command()
def version() -> None:
    print(__version__)


if __name__ == "__main__":
    app()
