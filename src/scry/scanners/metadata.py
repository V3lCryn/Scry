from __future__ import annotations

import phonenumbers
from phonenumbers import carrier, geocoder, timezone
from phonenumbers.phonenumberutil import PhoneNumberType

from scry.models import Evidence, EvidenceStatus, Target, TargetType
from scry.scanners.base import Scanner

_TYPE_NAMES = {
    PhoneNumberType.FIXED_LINE: "fixed_line",
    PhoneNumberType.MOBILE: "mobile",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "fixed_line_or_mobile",
    PhoneNumberType.TOLL_FREE: "toll_free",
    PhoneNumberType.PREMIUM_RATE: "premium_rate",
    PhoneNumberType.SHARED_COST: "shared_cost",
    PhoneNumberType.VOIP: "voip",
    PhoneNumberType.PERSONAL_NUMBER: "personal_number",
    PhoneNumberType.PAGER: "pager",
    PhoneNumberType.UAN: "uan",
    PhoneNumberType.VOICEMAIL: "voicemail",
    PhoneNumberType.UNKNOWN: "unknown",
}


class PhoneMetadataScanner(Scanner):
    name = "phone_metadata"
    supported_types = frozenset({TargetType.PHONE})

    async def scan(self, target: Target) -> list[Evidence]:
        parsed = phonenumbers.parse(target.canonical, None)
        region_code = phonenumbers.region_code_for_number(parsed)
        number_type = _TYPE_NAMES.get(phonenumbers.number_type(parsed), "unknown")
        description = geocoder.description_for_number(parsed, "en") or None
        carrier_name = carrier.name_for_number(parsed, "en") or None
        raw_timezones = list(timezone.time_zones_for_number(parsed))

        if number_type in {"mobile", "fixed_line_or_mobile"}:
            timezones = []
            timezone_note = (
                "No precise timezone can be inferred from an Australian mobile number."
            )
        else:
            timezones = raw_timezones
            timezone_note = None

        is_mobile = number_type in {"mobile", "fixed_line_or_mobile"}
        location_scope = "country_or_numbering_region" if is_mobile else "numbering_region"

        caveats: list[str] = []
        if carrier_name:
            caveats.append(
                "Carrier metadata is derived from numbering-plan allocations and may not reflect the current provider after number portability."
            )
        else:
            caveats.append("No carrier allocation was available from the local numbering metadata database.")
        if is_mobile:
            caveats.append(
                "Mobile numbers do not reveal a current physical location; any location shown is only a country or numbering-region label."
            )
        else:
            caveats.append(
                "Geographic labels describe numbering-plan areas, not a subscriber's current or exact location."
            )

        data = {
            **target.attributes,
            "valid": phonenumbers.is_valid_number(parsed),
            "possible": phonenumbers.is_possible_number(parsed),
            "region_code": region_code,
            "number_type": number_type,
            "location": description,
            "location_scope": location_scope,
            "timezones": timezones,
            "timezone_note": timezone_note,
            "carrier_allocation": carrier_name,
            "current_carrier_verified": False,
            "formats": {
                "e164": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
                "international": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
                "national": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL),
                "rfc3966": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.RFC3966),
            },
            "caveats": caveats,
        }
        return [Evidence(
            scanner=self.name,
            title="Phone numbering metadata",
            status=EvidenceStatus.INFO,
            confidence=0.95,
            summary=(
                "Validated numbering-plan metadata. Carrier and location fields are allocation-level hints, not live subscriber data."
            ),
            source="Google libphonenumber metadata",
            data=data,
        )]
