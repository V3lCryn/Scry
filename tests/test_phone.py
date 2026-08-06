import pytest

from scry.phone import InvalidPhoneNumber, parse_phone


def test_parse_australian_mobile():
    target = parse_phone("0412 345 678", "AU")
    assert target.canonical == "+61412345678"
    assert target.attributes["region_code"] == "AU"


def test_rejects_impossible_number():
    with pytest.raises(InvalidPhoneNumber):
        parse_phone("123", "AU")
