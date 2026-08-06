import asyncio

from scry.engine import ScanEngine
from scry.phone import parse_phone
from scry.scanners.metadata import PhoneMetadataScanner
from scry.scanners.search_queries import PublicSearchQueryScanner


def test_engine_runs_scanners():
    report = asyncio.run(ScanEngine([
        PhoneMetadataScanner(),
        PublicSearchQueryScanner(),
    ]).scan(parse_phone("0412 345 678", "AU")))
    assert len(report.evidence) == 2
    assert {e.scanner for e in report.evidence} == {"phone_metadata", "public_search_queries"}
