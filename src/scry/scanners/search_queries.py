from __future__ import annotations

from urllib.parse import quote_plus

from scry.models import Evidence, EvidenceStatus, Target, TargetType
from scry.scanners.base import Scanner


class PublicSearchQueryScanner(Scanner):
    """Generates passive exact-match searches; it does not submit requests."""

    name = "public_search_queries"
    supported_types = frozenset({TargetType.PHONE})

    async def scan(self, target: Target) -> list[Evidence]:
        variants = {
            target.canonical,
            target.canonical.removeprefix("+"),
            target.attributes["international"],
            target.attributes["national"],
            target.attributes["national"].replace(" ", ""),
        }
        queries = []
        for variant in sorted(variants):
            query = f'"{variant}"'
            queries.append({
                "query": query,
                "google": f"https://www.google.com/search?q={quote_plus(query)}",
                "bing": f"https://www.bing.com/search?q={quote_plus(query)}",
                "duckduckgo": f"https://duckduckgo.com/?q={quote_plus(query)}",
            })
        return [Evidence(
            scanner=self.name,
            title="Public exact-match search links",
            status=EvidenceStatus.INFO,
            confidence=0.0,
            summary=(
                "Prepared manual exact-match search links. "
                "Automated public-web verification is reported separately when enabled."
            ),
            source="generated locally",
            data={"variants": sorted(variants), "queries": queries},
        )]
