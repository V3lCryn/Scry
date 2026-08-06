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
from scry.timeline import build_timeline


def _positive_report() -> ScanReport:
    return ScanReport(
        target=parse_phone("0416 449 873", "AU"),
        evidence=[
            Evidence(
                scanner="phone_metadata",
                title="Phone numbering metadata",
                status=EvidenceStatus.INFO,
                confidence=0.95,
                summary="Validated numbering-plan metadata.",
                source="Google libphonenumber metadata",
                data={
                    "valid": True,
                    "possible": True,
                    "number_type": "mobile",
                    "carrier_allocation": "Vodafone",
                    "location": None,
                },
            ),
            Evidence(
                scanner="public_search_queries",
                title="Public exact-match search links",
                status=EvidenceStatus.INFO,
                confidence=0.0,
                summary="Prepared exact-match searches.",
                source="generated locally",
                data={
                    "queries": [
                        {"query": '"0416449873"'},
                        {"query": '"+61416449873"'},
                        {"query": '"61416449873"'},
                    ]
                },
            ),
            Evidence(
                scanner="public_web",
                title="Example Electrical Contact",
                status=EvidenceStatus.FOUND,
                confidence=0.95,
                summary="Verified an exact public phone reference.",
                source="example.test",
                url="https://example.test/contact",
                data={
                    "verification": "page_content",
                    "matched_variants": ["0416449873"],
                    "public_emails": ["contact@example.test"],
                    "organisations": [
                        "Example Electrical Pty Ltd",
                    ],
                    "addresses": [
                        "10 Test Street, Brisbane, QLD, 4000, AU",
                    ],
                    "business_identifiers": [
                        "ABN 12345678901",
                    ],
                    "social_links": [
                        "https://www.linkedin.com/company/example",
                    ],
                    "checked_at": "2026-08-06T05:00:00+00:00",
                },
            ),
        ],
    )


def test_positive_timeline_contains_all_core_stages() -> None:
    timeline = build_timeline(_positive_report())

    stages = [event.stage for event in timeline]

    assert stages == [
        "normalisation",
        "metadata",
        "discovery",
        "verification",
        "extraction",
        "correlation",
        "assessment",
    ]


def test_timeline_steps_are_sequential() -> None:
    timeline = build_timeline(_positive_report())

    assert [event.step for event in timeline] == list(
        range(1, len(timeline) + 1)
    )


def test_extraction_timeline_contains_business_context() -> None:
    timeline = build_timeline(_positive_report())

    extraction = next(
        event
        for event in timeline
        if event.stage == "extraction"
    )

    assert extraction.data is not None
    assert extraction.data["public_emails"] == [
        "contact@example.test"
    ]
    assert extraction.data["business_identifiers"] == [
        "ABN 12345678901"
    ]


def test_no_match_timeline_records_failed_verification() -> None:
    report = ScanReport(
        target=parse_phone("0416 449 873", "AU"),
        evidence=[
            Evidence(
                scanner="public_web",
                title="Public web search",
                status=EvidenceStatus.NOT_FOUND,
                confidence=0.0,
                summary="No verified exact public match.",
                source="Bing RSS",
                data={
                    "results_checked": 16,
                    "errors": [],
                },
            )
        ],
    )

    timeline = build_timeline(report)

    verification = next(
        event
        for event in timeline
        if event.stage == "verification"
    )

    assert verification.status == "not_found"
    assert "16 unique public result" in verification.detail


def test_json_report_contains_timeline(
    tmp_path: Path,
) -> None:
    output = tmp_path / "report.json"

    write_json(_positive_report(), output)

    report = json.loads(output.read_text())

    assert "timeline" in report
    assert report["timeline"][0]["stage"] == "normalisation"
    assert report["timeline"][-1]["stage"] == "assessment"
