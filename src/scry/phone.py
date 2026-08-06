from __future__ import annotations

import re

from .models import Target, TargetType


class InvalidPhoneNumber(ValueError):
    pass


_REGION_DIAL_CODES = {"AU": "61", "US": "1", "CA": "1", "GB": "44", "NZ": "64"}


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def parse_phone(value: str, region: str | None = None) -> Target:
    raw = value.strip()
    if not raw:
        raise InvalidPhoneNumber("A phone number is required.")

    region = region.upper() if region else None
    digits = _digits(raw)

    if raw.startswith("+"):
        if not 8 <= len(digits) <= 15:
            raise InvalidPhoneNumber("International numbers must contain 8 to 15 digits.")
        canonical = f"+{digits}"
    else:
        if not region:
            raise InvalidPhoneNumber("Local numbers require --region, for example --region AU.")
        dial_code = _REGION_DIAL_CODES.get(region)
        if not dial_code:
            raise InvalidPhoneNumber(f"Region {region!r} is not supported by the built-in parser yet; use E.164 format starting with +.")
        if region == "AU":
            if len(digits) != 10 or not digits.startswith("0"):
                raise InvalidPhoneNumber("Australian local numbers must contain 10 digits and begin with 0.")
            canonical = f"+61{digits[1:]}"
        else:
            local = digits[1:] if digits.startswith("0") else digits
            canonical = f"+{dial_code}{local}"

    if not 8 <= len(canonical.removeprefix("+")) <= 15:
        raise InvalidPhoneNumber("The resulting E.164 number is outside the valid length range.")

    detected_region = "AU" if canonical.startswith("+61") else region
    national = f"0{canonical[3:]}" if detected_region == "AU" else canonical
    return Target(
        raw=value,
        type=TargetType.PHONE,
        canonical=canonical,
        attributes={
            "international": canonical,
            "national": national,
            "region_code": detected_region,
            "country_code": "61" if detected_region == "AU" else None,
            "national_number": national,
        },
    )
