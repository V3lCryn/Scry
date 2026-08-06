from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .models import ScanReport


def print_terminal(report: ScanReport) -> None:
    console = Console()
    console.print(f"[bold]Scry report[/bold] for [cyan]{report.target.canonical}[/cyan]")
    table = Table(show_header=True, header_style="bold")
    table.add_column("Scanner")
    table.add_column("Result")
    table.add_column("Summary")
    for evidence in report.evidence:
        table.add_row(evidence.scanner, evidence.status.value, evidence.summary)
    console.print(table)

    for evidence in report.evidence:
        if evidence.data:
            console.print(f"\n[bold]{evidence.title}[/bold]")
            console.print_json(json.dumps(evidence.data, default=str))


def write_json(report: ScanReport, path: Path) -> None:
    path.write_text(json.dumps(report.to_dict(), indent=2, default=str), encoding="utf-8")
