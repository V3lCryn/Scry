from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .models import (
    EntityType,
    Relationship,
    RelationshipType,
    ScanReport,
)


@dataclass(slots=True, frozen=True)
class EntityNode:
    type: EntityType
    value: str

    @property
    def key(self) -> tuple[str, str]:
        return self.type.value, self.value


@dataclass(slots=True, frozen=True)
class EdgeEvidence:
    source: str
    confidence: float
    url: str | None = None


@dataclass(slots=True)
class IntelligenceEdge:
    source: EntityNode
    relationship: RelationshipType
    target: EntityNode
    confidence: float
    evidence: list[EdgeEvidence] = field(default_factory=list)

    @property
    def key(
        self,
    ) -> tuple[tuple[str, str], str, tuple[str, str]]:
        return (
            self.source.key,
            self.relationship.value,
            self.target.key,
        )


class IntelligenceGraph:
    """Deduplicated intelligence nodes and relationships."""

    def __init__(self) -> None:
        self._nodes: dict[tuple[str, str], EntityNode] = {}
        self._edges: dict[
            tuple[tuple[str, str], str, tuple[str, str]],
            IntelligenceEdge,
        ] = {}

    @staticmethod
    def _normalise_value(
        entity_type: EntityType,
        value: str,
    ) -> str:
        normalised = value.strip()

        if entity_type is EntityType.EMAIL:
            return normalised.lower()

        return normalised

    def add_node(
        self,
        entity_type: EntityType,
        value: str,
    ) -> EntityNode:
        normalised = self._normalise_value(entity_type, value)

        if not normalised:
            raise ValueError("Graph node values cannot be empty.")

        key = (entity_type.value, normalised)

        if key not in self._nodes:
            self._nodes[key] = EntityNode(
                type=entity_type,
                value=normalised,
            )

        return self._nodes[key]

    def add_edge(
        self,
        *,
        source_type: EntityType,
        source_value: str,
        relationship: RelationshipType,
        target_type: EntityType,
        target_value: str,
        confidence: float,
        evidence_source: str,
        evidence_url: str | None = None,
    ) -> IntelligenceEdge:
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("Confidence must be between 0.0 and 1.0.")

        source = self.add_node(source_type, source_value)
        target = self.add_node(target_type, target_value)

        key = (
            source.key,
            relationship.value,
            target.key,
        )

        edge_evidence = EdgeEvidence(
            source=evidence_source,
            confidence=confidence,
            url=evidence_url,
        )

        if key not in self._edges:
            self._edges[key] = IntelligenceEdge(
                source=source,
                relationship=relationship,
                target=target,
                confidence=confidence,
                evidence=[edge_evidence],
            )
            return self._edges[key]

        edge = self._edges[key]
        edge.confidence = max(edge.confidence, confidence)

        if edge_evidence not in edge.evidence:
            edge.evidence.append(edge_evidence)

        return edge

    def add_relationship(
        self,
        relationship: Relationship,
    ) -> IntelligenceEdge:
        return self.add_edge(
            source_type=relationship.source_type,
            source_value=relationship.source_value,
            relationship=relationship.relationship,
            target_type=relationship.target_type,
            target_value=relationship.target_value,
            confidence=relationship.confidence,
            evidence_source=relationship.evidence_source,
            evidence_url=relationship.evidence_url,
        )

    @classmethod
    def from_report(
        cls,
        report: ScanReport,
    ) -> IntelligenceGraph:
        graph = cls()

        graph.add_node(
            EntityType.PHONE,
            report.target.canonical,
        )

        for relationship in report.relationships():
            graph.add_relationship(relationship)

        return graph

    @property
    def nodes(self) -> tuple[EntityNode, ...]:
        return tuple(
            sorted(
                self._nodes.values(),
                key=lambda node: node.key,
            )
        )

    @property
    def edges(self) -> tuple[IntelligenceEdge, ...]:
        return tuple(
            sorted(
                self._edges.values(),
                key=lambda edge: edge.key,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [
                asdict(node)
                for node in self.nodes
            ],
            "edges": [
                {
                    "source": asdict(edge.source),
                    "relationship": edge.relationship.value,
                    "target": asdict(edge.target),
                    "confidence": edge.confidence,
                    "evidence": [
                        asdict(item)
                        for item in edge.evidence
                    ],
                }
                for edge in self.edges
            ],
        }
