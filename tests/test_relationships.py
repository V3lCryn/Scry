from scry.models import (
    EntityType,
    Evidence,
    EvidenceStatus,
    RelationshipType,
    ScanReport,
    Target,
    TargetType,
)


def test_report_builds_public_context_relationships() -> None:
    target = Target(
        raw="0416 449 873",
        type=TargetType.PHONE,
        canonical="+61416449873",
    )

    evidence = Evidence(
        scanner="public_web",
        title="Example Plumbing",
        status=EvidenceStatus.FOUND,
        confidence=0.95,
        summary="Verified exact public reference.",
        source="example.test",
        url="https://example.test/contact",
        data={
            "public_emails": [
                "contact@example.com",
                "service@example.com",
            ],
            "organisations": [
                "Example Plumbing Pty Ltd",
            ],
        },
    )

    report = ScanReport(
        target=target,
        evidence=[evidence],
    )

    relationships = report.relationships()

    assert len(relationships) == 4

    assert any(
        item.relationship is RelationshipType.APPEARED_ON
        and item.target_type is EntityType.WEBSITE
        and item.target_value == "https://example.test/contact"
        for item in relationships
    )

    assert any(
        item.relationship is RelationshipType.PUBLISHED_WITH
        and item.target_type is EntityType.EMAIL
        and item.target_value == "contact@example.com"
        for item in relationships
    )

    assert any(
        item.relationship is RelationshipType.ASSOCIATED_WITH
        and item.target_type is EntityType.ORGANISATION
        and item.target_value == "Example Plumbing Pty Ltd"
        for item in relationships
    )


def test_report_deduplicates_relationships() -> None:
    target = Target(
        raw="0416 449 873",
        type=TargetType.PHONE,
        canonical="+61416449873",
    )

    evidence = Evidence(
        scanner="public_web",
        title="Duplicate example",
        status=EvidenceStatus.FOUND,
        confidence=0.95,
        summary="Verified exact public reference.",
        source="example.test",
        url="https://example.test/contact",
        data={
            "public_emails": [
                "CONTACT@example.com",
                "contact@example.com",
            ],
            "organisations": [
                "Example Plumbing Pty Ltd",
                "Example Plumbing Pty Ltd",
            ],
        },
    )

    report = ScanReport(
        target=target,
        evidence=[evidence],
    )

    relationships = report.relationships()

    email_relationships = [
        item
        for item in relationships
        if item.target_type is EntityType.EMAIL
    ]
    organisation_relationships = [
        item
        for item in relationships
        if item.target_type is EntityType.ORGANISATION
    ]

    assert len(email_relationships) == 1
    assert len(organisation_relationships) == 1


def test_unverified_evidence_creates_no_relationships() -> None:
    target = Target(
        raw="0416 449 873",
        type=TargetType.PHONE,
        canonical="+61416449873",
    )

    evidence = Evidence(
        scanner="public_web",
        title="No match",
        status=EvidenceStatus.NOT_FOUND,
        confidence=0.0,
        summary="No verified match.",
        source="Bing RSS",
        data={
            "public_emails": ["should-not@example.com"],
            "organisations": ["Should Not Appear Pty Ltd"],
        },
    )

    report = ScanReport(
        target=target,
        evidence=[evidence],
    )

    assert report.relationships() == []
