from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class TargetType(StrEnum):
    PHONE = "phone"


class EvidenceStatus(StrEnum):
    INFO = "info"
    FOUND = "found"
    NOT_FOUND = "not_found"
    ERROR = "error"


@dataclass(slots=True, frozen=True)
class Target:
    raw: str
    type: TargetType
    canonical: str
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class Evidence:
    scanner: str
    title: str
    status: EvidenceStatus
    confidence: float
    summary: str
    source: str
    url: str | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ScanReport:
    target: Target
    evidence: list[Evidence]
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
