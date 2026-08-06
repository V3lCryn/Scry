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

    relationships = report.relationships()

    console.print("\n[bold]Relationships[/bold]")

    if not relationships:
        console.print(
            "[dim]No verified public relationships were derived.[/dim]"
        )
    else:
        relationship_table = Table(
            show_header=True,
            header_style="bold",
        )
        relationship_table.add_column("Source")
        relationship_table.add_column("Relationship")
        relationship_table.add_column("Target")
        relationship_table.add_column("Confidence", justify="right")
        relationship_table.add_column("Evidence")

        for relationship in relationships:
            source = (
                f"{relationship.source_type.value}: "
                f"{relationship.source_value}"
            )
            target = (
                f"{relationship.target_type.value}: "
                f"{relationship.target_value}"
            )
            confidence = f"{relationship.confidence:.0%}"
            evidence_source = relationship.evidence_source

            if relationship.evidence_url:
                evidence_source = (
                    f"{evidence_source}\n"
                    f"{relationship.evidence_url}"
                )

            relationship_table.add_row(
                source,
                relationship.relationship.value,
                target,
                confidence,
                evidence_source,
            )

        console.print(relationship_table)


def write_json(report: ScanReport, path: Path) -> None:
    path.write_text(json.dumps(report.to_dict(), indent=2, default=str), encoding="utf-8")
