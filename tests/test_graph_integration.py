from __future__ import annotations

import json
from pathlib import Path

from scry.models import (
    Evidence,
    EvidenceStatus,
    ScanReport,
)
from scry.phone import parse_phone
from scry.reporting import write_json


def _report() -> ScanReport:
    return ScanReport(
        target=parse_phone("0416 449 873", "AU"),
        evidence=[
            Evidence(
                scanner="public_web",
                title="Example Plumbing",
                status=EvidenceStatus.FOUND,
                confidence=0.95,
                summary="Verified exact public reference.",
                source="example.test",
                url="https://example.test/contact",
                data={
                    "verification": "page_content",
                    "public_emails": [
                        "contact@example.com",
                    ],
                    "organisations": [
                        "Example Plumbing Pty Ltd",
                    ],
                },
            )
        ],
    )


def test_json_report_contains_graph(tmp_path: Path) -> None:
    output = tmp_path / "report.json"

    write_json(_report(), output)

    report = json.loads(output.read_text())

    assert "graph" in report
    assert len(report["graph"]["nodes"]) == 4
    assert len(report["graph"]["edges"]) == 3


def test_graph_and_relationships_remain_consistent(
    tmp_path: Path,
) -> None:
    output = tmp_path / "report.json"

    write_json(_report(), output)

    report = json.loads(output.read_text())

    relationship_types = {
        item["relationship"]
        for item in report["relationships"]
    }

    graph_relationship_types = {
        item["relationship"]
        for item in report["graph"]["edges"]
    }

    assert graph_relationship_types == relationship_types


def test_confidence_uses_graph_relationship_count(
    tmp_path: Path,
) -> None:
    output = tmp_path / "report.json"

    write_json(_report(), output)

    report = json.loads(output.read_text())

    assert report["confidence"]["relationships"] == 3
    assert report["confidence"]["score"] == 1.0


def test_no_match_report_contains_phone_only_graph(
    tmp_path: Path,
) -> None:
    report = ScanReport(
        target=parse_phone("0416 449 873", "AU"),
        evidence=[
            Evidence(
                scanner="public_web",
                title="No result",
                status=EvidenceStatus.NOT_FOUND,
                confidence=0.0,
                summary="No verified public match.",
                source="Bing RSS",
            )
        ],
    )

    output = tmp_path / "report.json"
    write_json(report, output)

    data = json.loads(output.read_text())

    assert len(data["graph"]["nodes"]) == 1
    assert data["graph"]["nodes"][0]["type"] == "phone"
    assert data["graph"]["edges"] == []
    assert data["confidence"]["relationships"] == 0
