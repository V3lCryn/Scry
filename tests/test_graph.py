from __future__ import annotations

import pytest

from scry.graph import IntelligenceGraph
from scry.models import (
    EntityType,
    Evidence,
    EvidenceStatus,
    RelationshipType,
    ScanReport,
    Target,
    TargetType,
)


def _report() -> ScanReport:
    return ScanReport(
        target=Target(
            raw="0416 449 873",
            type=TargetType.PHONE,
            canonical="+61416449873",
        ),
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


def test_graph_builds_from_report() -> None:
    graph = IntelligenceGraph.from_report(_report())

    assert len(graph.nodes) == 4
    assert len(graph.edges) == 3

    node_types = {
        node.type
        for node in graph.nodes
    }

    assert node_types == {
        EntityType.PHONE,
        EntityType.EMAIL,
        EntityType.ORGANISATION,
        EntityType.WEBSITE,
    }


def test_graph_deduplicates_email_nodes() -> None:
    graph = IntelligenceGraph()

    first = graph.add_node(
        EntityType.EMAIL,
        "CONTACT@example.com",
    )
    second = graph.add_node(
        EntityType.EMAIL,
        "contact@example.com",
    )

    assert first is second
    assert len(graph.nodes) == 1
    assert first.value == "contact@example.com"


def test_graph_merges_duplicate_edge_evidence() -> None:
    graph = IntelligenceGraph()

    graph.add_edge(
        source_type=EntityType.PHONE,
        source_value="+61416449873",
        relationship=RelationshipType.PUBLISHED_WITH,
        target_type=EntityType.EMAIL,
        target_value="contact@example.com",
        confidence=0.80,
        evidence_source="source-one.test",
        evidence_url="https://source-one.test/contact",
    )

    graph.add_edge(
        source_type=EntityType.PHONE,
        source_value="+61416449873",
        relationship=RelationshipType.PUBLISHED_WITH,
        target_type=EntityType.EMAIL,
        target_value="contact@example.com",
        confidence=0.95,
        evidence_source="source-two.test",
        evidence_url="https://source-two.test/contact",
    )

    assert len(graph.edges) == 1

    edge = graph.edges[0]

    assert edge.confidence == 0.95
    assert len(edge.evidence) == 2


def test_duplicate_identical_evidence_is_not_repeated() -> None:
    graph = IntelligenceGraph()

    kwargs = {
        "source_type": EntityType.PHONE,
        "source_value": "+61416449873",
        "relationship": RelationshipType.APPEARED_ON,
        "target_type": EntityType.WEBSITE,
        "target_value": "https://example.test/contact",
        "confidence": 0.95,
        "evidence_source": "example.test",
        "evidence_url": "https://example.test/contact",
    }

    graph.add_edge(**kwargs)
    graph.add_edge(**kwargs)

    assert len(graph.edges) == 1
    assert len(graph.edges[0].evidence) == 1


def test_graph_rejects_invalid_confidence() -> None:
    graph = IntelligenceGraph()

    with pytest.raises(
        ValueError,
        match="Confidence must be",
    ):
        graph.add_edge(
            source_type=EntityType.PHONE,
            source_value="+61416449873",
            relationship=RelationshipType.APPEARED_ON,
            target_type=EntityType.WEBSITE,
            target_value="https://example.test",
            confidence=1.25,
            evidence_source="example.test",
        )


def test_graph_serialises_to_dictionary() -> None:
    graph = IntelligenceGraph.from_report(_report())
    output = graph.to_dict()

    assert len(output["nodes"]) == 4
    assert len(output["edges"]) == 3

    relationships = {
        edge["relationship"]
        for edge in output["edges"]
    }

    assert relationships == {
        "appeared_on",
        "associated_with",
        "published_with",
    }
