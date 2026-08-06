from __future__ import annotations

import asyncio

from .models import Evidence, EvidenceStatus, ScanReport, Target
from .scanners.base import Scanner


class ScanEngine:
    def __init__(self, scanners: list[Scanner], timeout: float = 15.0) -> None:
        self.scanners = scanners
        self.timeout = timeout

    async def _run(self, scanner: Scanner, target: Target) -> list[Evidence]:
        try:
            return await asyncio.wait_for(scanner.scan(target), timeout=self.timeout)
        except Exception as exc:  # scanner isolation is intentional
            return [Evidence(
                scanner=scanner.name,
                title="Scanner error",
                status=EvidenceStatus.ERROR,
                confidence=0.0,
                summary=str(exc),
                source="runtime",
            )]

    async def scan(self, target: Target) -> ScanReport:
        active = [scanner for scanner in self.scanners if scanner.supports(target)]
        results = await asyncio.gather(*(self._run(scanner, target) for scanner in active))
        return ScanReport(target=target, evidence=[item for group in results for item in group])
