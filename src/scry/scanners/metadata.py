from __future__ import annotations

from scry.models import Evidence, EvidenceStatus, Target, TargetType
from scry.scanners.base import Scanner


class PhoneMetadataScanner(Scanner):
    name = "phone_metadata"
    supported_types = frozenset({TargetType.PHONE})

    async def scan(self, target: Target) -> list[Evidence]:
        region = target.attributes.get("region_code")
        number_type = "unknown"
        timezones: list[str] = []
        if region == "AU":
            national = str(target.attributes.get("national", ""))
            number_type = "mobile" if national.startswith("04") else "fixed_or_service"
            timezones = ["Australia/* (cannot be inferred reliably from a mobile number)"]

        data = {
            **target.attributes,
            "number_type": number_type,
            "timezones": timezones,
            "carrier": None,
            "note": "Built-in metadata is deliberately conservative. Install the optional phone extra later for richer numbering-plan metadata.",
        }
        return [Evidence(
            scanner=self.name,
            title="Phone numbering metadata",
            status=EvidenceStatus.INFO,
            confidence=0.8 if region else 0.5,
            summary="Number-format metadata only; this does not identify, verify, or locate a subscriber.",
            source="Scry built-in numbering rules",
            data=data,
        )]
