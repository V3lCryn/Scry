from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .confidence import summarize_report
from .graph import IntelligenceGraph
from .models import ScanReport
from .timeline import build_timeline


def print_terminal(report: ScanReport) -> None:
    console = Console()

    console.print(
        f"[bold]Scry report[/bold] for "
        f"[cyan]{report.target.canonical}[/cyan]"
    )

    table = Table(
        show_header=True,
        header_style="bold",
    )
    table.add_column("Scanner")
    table.add_column("Result")
    table.add_column("Summary")

    for evidence in report.evidence:
        table.add_row(
            evidence.scanner,
            evidence.status.value,
            evidence.summary,
        )

    console.print(table)

    for evidence in report.evidence:
        if evidence.data:
            console.print(f"\n[bold]{evidence.title}[/bold]")
            console.print_json(
                json.dumps(
                    evidence.data,
                    default=str,
                )
            )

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
        relationship_table.add_column(
            "Confidence",
            justify="right",
        )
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

    confidence = summarize_report(report)

    console.print("\n[bold]Confidence[/bold]")

    confidence_table = Table(
        show_header=False,
        box=None,
        pad_edge=False,
    )
    confidence_table.add_column(
        "Field",
        style="bold",
    )
    confidence_table.add_column("Value")

    confidence_table.add_row(
        "Level",
        confidence.level.upper(),
    )
    confidence_table.add_row(
        "Score",
        f"{confidence.score:.0%}",
    )
    confidence_table.add_row(
        "Verified evidence",
        str(confidence.verified_evidence),
    )
    confidence_table.add_row(
        "Relationships",
        str(confidence.relationships),
    )

    console.print(confidence_table)

    if confidence.reasons:
        console.print("[bold]Reasoning[/bold]")

        for reason in confidence.reasons:
            console.print(f"  • {reason}")

    timeline = build_timeline(report)

    console.print("\n[bold]Evidence timeline[/bold]")

    timeline_table = Table(
        show_header=True,
        header_style="bold",
    )
    timeline_table.add_column("#", justify="right")
    timeline_table.add_column("Stage")
    timeline_table.add_column("Status")
    timeline_table.add_column("Event")
    timeline_table.add_column("Detail")

    for event in timeline:
        timeline_table.add_row(
            str(event.step),
            event.stage,
            event.status,
            event.title,
            event.detail,
        )

    console.print(timeline_table)


def write_json(
    report: ScanReport,
    path: Path,
) -> None:
    output = report.to_dict()
    output["graph"] = IntelligenceGraph.from_report(report).to_dict()
    output["confidence"] = summarize_report(report).to_dict()
    output["timeline"] = [
        event.to_dict()
        for event in build_timeline(report)
    ]

    path.write_text(
        json.dumps(
            output,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
