from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from .confidence import summarize_report
from .graph import IntelligenceGraph
from .models import EvidenceStatus, ScanReport


@dataclass(slots=True, frozen=True)
class TimelineEvent:
    step: int
    stage: str
    status: str
    title: str
    detail: str
    source: str | None = None
    url: str | None = None
    timestamp: str | None = None
    data: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _evidence_timestamp(data: dict[str, Any]) -> str | None:
    value = data.get("checked_at")

    if isinstance(value, str) and value.strip():
        return value

    return None


def build_timeline(report: ScanReport) -> list[TimelineEvent]:
    events: list[TimelineEvent] = []

    def add(
        *,
        stage: str,
        status: str,
        title: str,
        detail: str,
        source: str | None = None,
        url: str | None = None,
        timestamp: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        events.append(
            TimelineEvent(
                step=len(events) + 1,
                stage=stage,
                status=status,
                title=title,
                detail=detail,
                source=source,
                url=url,
                timestamp=timestamp,
                data=data,
            )
        )

    add(
        stage="normalisation",
        status="complete",
        title="Target normalised",
        detail=(
            f"Converted the supplied phone number to "
            f"{report.target.canonical}."
        ),
        source="local parser",
        data={
            "target_type": report.target.type.value,
            "canonical": report.target.canonical,
        },
    )

    for evidence in report.evidence:
        timestamp = _evidence_timestamp(evidence.data)

        if evidence.scanner == "phone_metadata":
            add(
                stage="metadata",
                status=evidence.status.value,
                title=evidence.title,
                detail=evidence.summary,
                source=evidence.source,
                url=evidence.url,
                timestamp=timestamp,
                data={
                    "valid": evidence.data.get("valid"),
                    "possible": evidence.data.get("possible"),
                    "number_type": evidence.data.get("number_type"),
                    "carrier_allocation": evidence.data.get(
                        "carrier_allocation"
                    ),
                    "location": evidence.data.get("location"),
                },
            )
            continue

        if evidence.scanner == "public_search_queries":
            queries = evidence.data.get("queries", [])
            query_count = len(queries) if isinstance(queries, list) else 0

            add(
                stage="discovery",
                status=evidence.status.value,
                title="Exact-match searches prepared",
                detail=(
                    f"Prepared {query_count} exact-match public "
                    "search query variant(s)."
                ),
                source=evidence.source,
                timestamp=timestamp,
                data={
                    "query_count": query_count,
                },
            )
            continue

        if evidence.scanner == "public_web":
            verification = evidence.data.get("verification")

            if evidence.status is EvidenceStatus.FOUND:
                add(
                    stage="verification",
                    status="verified",
                    title=evidence.title,
                    detail=evidence.summary,
                    source=evidence.source,
                    url=evidence.url,
                    timestamp=timestamp,
                    data={
                        "verification": verification,
                        "matched_variants": evidence.data.get(
                            "matched_variants",
                            [],
                        ),
                    },
                )

                extracted: dict[str, Any] = {}

                for key in (
                    "public_emails",
                    "organisations",
                    "addresses",
                    "business_identifiers",
                    "social_links",
                    "open_graph",
                ):
                    value = evidence.data.get(key)

                    if value:
                        extracted[key] = value

                if extracted:
                    add(
                        stage="extraction",
                        status="complete",
                        title="Public context extracted",
                        detail=(
                            "Extracted structured public information "
                            "from the verified page."
                        ),
                        source=evidence.source,
                        url=evidence.url,
                        timestamp=timestamp,
                        data=extracted,
                    )
            else:
                results_checked = evidence.data.get("results_checked")

                detail = evidence.summary
                if isinstance(results_checked, int):
                    detail = (
                        f"{detail} Checked {results_checked} "
                        "unique public result(s)."
                    )

                add(
                    stage="verification",
                    status=evidence.status.value,
                    title=evidence.title,
                    detail=detail,
                    source=evidence.source,
                    url=evidence.url,
                    timestamp=timestamp,
                    data={
                        "results_checked": results_checked,
                        "errors": evidence.data.get("errors", []),
                    },
                )
            continue

        add(
            stage="scanner",
            status=evidence.status.value,
            title=evidence.title,
            detail=evidence.summary,
            source=evidence.source,
            url=evidence.url,
            timestamp=timestamp,
        )

    graph = IntelligenceGraph.from_report(report)

    add(
        stage="correlation",
        status="complete",
        title="Intelligence graph built",
        detail=(
            f"Built a graph containing {len(graph.nodes)} node(s) "
            f"and {len(graph.edges)} edge(s)."
        ),
        source="Scry graph engine",
        data={
            "nodes": len(graph.nodes),
            "edges": len(graph.edges),
        },
    )

    confidence = summarize_report(report)

    add(
        stage="assessment",
        status=confidence.level,
        title="Confidence assessed",
        detail=(
            f"Overall confidence: {confidence.level.upper()} "
            f"({confidence.score:.0%})."
        ),
        source="Scry confidence engine",
        timestamp=datetime.now(UTC).isoformat(),
        data=confidence.to_dict(),
    )

    return events
