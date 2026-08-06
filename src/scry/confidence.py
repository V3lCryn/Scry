from __future__ import annotations

from dataclasses import asdict, dataclass

from .graph import IntelligenceGraph
from .models import EntityType, EvidenceStatus, ScanReport


@dataclass(slots=True, frozen=True)
class ConfidenceSummary:
    score: float
    level: str
    verified_evidence: int
    relationships: int
    reasons: list[str]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _level(score: float) -> str:
    if score >= 0.90:
        return "verified"
    if score >= 0.75:
        return "high"
    if score >= 0.50:
        return "moderate"
    if score > 0:
        return "low"
    return "none"


def summarize_report(report: ScanReport) -> ConfidenceSummary:
    verified = [
        item
        for item in report.evidence
        if item.status is EvidenceStatus.FOUND
    ]
    graph = IntelligenceGraph.from_report(report)
    relationships = graph.edges
    reasons: list[str] = []

    if not verified:
        reasons.append(
            "No publicly accessible source contained a verified exact match."
        )
        return ConfidenceSummary(
            score=0.0,
            level="none",
            verified_evidence=0,
            relationships=0,
            reasons=reasons,
        )

    strongest = max(item.confidence for item in verified)
    score = strongest

    exact_matches = sum(
        1
        for item in verified
        if item.data.get("verification") == "page_content"
    )
    if exact_matches:
        reasons.append(
            f"{exact_matches} public page(s) contained a verified exact number match."
        )

    organisations = {
        edge.target.value
        for edge in relationships
        if edge.target.type is EntityType.ORGANISATION
    }
    emails = {
        edge.target.value
        for edge in relationships
        if edge.target.type is EntityType.EMAIL
    }
    websites = {
        edge.target.value
        for edge in relationships
        if edge.target.type is EntityType.WEBSITE
    }

    if websites:
        score += min(0.02 * len(websites), 0.04)
        reasons.append(
            f"The number was verified on {len(websites)} public website(s)."
        )

    if organisations:
        score += min(0.02 * len(organisations), 0.04)
        reasons.append(
            f"{len(organisations)} organisation association(s) were extracted."
        )

    if emails:
        score += min(0.01 * len(emails), 0.03)
        reasons.append(
            f"{len(emails)} public email relationship(s) were extracted."
        )

    score = min(score, 1.0)

    return ConfidenceSummary(
        score=score,
        level=_level(score),
        verified_evidence=len(verified),
        relationships=len(relationships),
        reasons=reasons,
    )
