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


class EntityType(StrEnum):
    PHONE = "phone"
    EMAIL = "email"
    ORGANISATION = "organisation"
    WEBSITE = "website"
    ADDRESS = "address"
    BUSINESS_ID = "business_id"
    SOCIAL_PROFILE = "social_profile"


class RelationshipType(StrEnum):
    PUBLISHED_WITH = "published_with"
    ASSOCIATED_WITH = "associated_with"
    APPEARED_ON = "appeared_on"
    HAS_ADDRESS = "has_address"
    IDENTIFIED_BY = "identified_by"
    LINKS_TO = "links_to"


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


@dataclass(slots=True, frozen=True)
class Relationship:
    source_type: EntityType
    source_value: str
    relationship: RelationshipType
    target_type: EntityType
    target_value: str
    confidence: float
    evidence_source: str
    evidence_url: str | None = None


@dataclass(slots=True)
class ScanReport:
    target: Target
    evidence: list[Evidence]
    errors: list[str] = field(default_factory=list)

    def relationships(self) -> list[Relationship]:
        relationships: list[Relationship] = []
        seen: set[tuple[str, str, str, str, str]] = set()

        def add_relationship(item: Relationship) -> None:
            key = (
                item.source_type.value,
                item.source_value,
                item.relationship.value,
                item.target_type.value,
                item.target_value,
            )

            if key in seen:
                return

            seen.add(key)
            relationships.append(item)

        for evidence in self.evidence:
            if evidence.status is not EvidenceStatus.FOUND:
                continue

            page_url = evidence.url

            if page_url:
                add_relationship(
                    Relationship(
                        source_type=EntityType.PHONE,
                        source_value=self.target.canonical,
                        relationship=RelationshipType.APPEARED_ON,
                        target_type=EntityType.WEBSITE,
                        target_value=page_url,
                        confidence=evidence.confidence,
                        evidence_source=evidence.source,
                        evidence_url=page_url,
                    )
                )

            public_emails = evidence.data.get("public_emails", [])

            if isinstance(public_emails, list):
                for email in public_emails:
                    if not isinstance(email, str):
                        continue

                    normalised_email = email.strip().lower()

                    if not normalised_email:
                        continue

                    add_relationship(
                        Relationship(
                            source_type=EntityType.PHONE,
                            source_value=self.target.canonical,
                            relationship=RelationshipType.PUBLISHED_WITH,
                            target_type=EntityType.EMAIL,
                            target_value=normalised_email,
                            confidence=evidence.confidence,
                            evidence_source=evidence.source,
                            evidence_url=page_url,
                        )
                    )

            if page_url:
                addresses = evidence.data.get("addresses", [])

                if isinstance(addresses, list):
                    for address in addresses:
                        if not isinstance(address, str) or not address.strip():
                            continue

                        add_relationship(
                            Relationship(
                                source_type=EntityType.WEBSITE,
                                source_value=page_url,
                                relationship=RelationshipType.HAS_ADDRESS,
                                target_type=EntityType.ADDRESS,
                                target_value=address.strip(),
                                confidence=evidence.confidence,
                                evidence_source=evidence.source,
                                evidence_url=page_url,
                            )
                        )

                identifiers = evidence.data.get(
                    "business_identifiers",
                    [],
                )

                if isinstance(identifiers, list):
                    for identifier in identifiers:
                        if (
                            not isinstance(identifier, str)
                            or not identifier.strip()
                        ):
                            continue

                        add_relationship(
                            Relationship(
                                source_type=EntityType.WEBSITE,
                                source_value=page_url,
                                relationship=(
                                    RelationshipType.IDENTIFIED_BY
                                ),
                                target_type=EntityType.BUSINESS_ID,
                                target_value=identifier.strip(),
                                confidence=evidence.confidence,
                                evidence_source=evidence.source,
                                evidence_url=page_url,
                            )
                        )

                social_links = evidence.data.get("social_links", [])

                if isinstance(social_links, list):
                    for social_link in social_links:
                        if (
                            not isinstance(social_link, str)
                            or not social_link.strip()
                        ):
                            continue

                        add_relationship(
                            Relationship(
                                source_type=EntityType.WEBSITE,
                                source_value=page_url,
                                relationship=RelationshipType.LINKS_TO,
                                target_type=EntityType.SOCIAL_PROFILE,
                                target_value=social_link.strip(),
                                confidence=evidence.confidence,
                                evidence_source=evidence.source,
                                evidence_url=page_url,
                            )
                        )

            organisations = evidence.data.get("organisations", [])

            if isinstance(organisations, list):
                for organisation in organisations:
                    if not isinstance(organisation, str):
                        continue

                    normalised_organisation = organisation.strip()

                    if not normalised_organisation:
                        continue

                    add_relationship(
                        Relationship(
                            source_type=EntityType.PHONE,
                            source_value=self.target.canonical,
                            relationship=RelationshipType.ASSOCIATED_WITH,
                            target_type=EntityType.ORGANISATION,
                            target_value=normalised_organisation,
                            confidence=evidence.confidence,
                            evidence_source=evidence.source,
                            evidence_url=page_url,
                        )
                    )

        return relationships

    def to_dict(self) -> dict[str, Any]:
        output = asdict(self)
        output["relationships"] = [
            asdict(relationship)
            for relationship in self.relationships()
        ]
        return output
