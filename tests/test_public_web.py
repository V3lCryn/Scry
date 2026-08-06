from scry.phone import parse_phone
from scry.scanners.public_web import PublicWebScanner


def test_variants_include_e164_and_national():
    target = parse_phone("0412 345 678", "AU")
    variants = PublicWebScanner._variants(target)
    assert "+61412345678" in variants
    assert "0412345678" in variants


def test_digits_normalisation():
    assert PublicWebScanner._digits("+61 412-345-678") == "61412345678"
