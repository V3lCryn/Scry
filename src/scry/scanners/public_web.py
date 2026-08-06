from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlencode, urlparse
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup

from scry.models import Evidence, EvidenceStatus, Target, TargetType
from scry.scanners.base import Scanner


@dataclass(slots=True, frozen=True)
class SearchHit:
    title: str
    url: str
    snippet: str
    query: str


class PublicWebScanner(Scanner):
    """Discover and verify phone-number references on public web pages.

    Discovery uses Bing's public RSS result format. Verification fetches only
    ordinary publicly accessible HTTP(S) pages and checks their visible text.
    It does not authenticate, bypass controls, or probe account-registration
    endpoints.
    """

    name = "public_web"
    supported_types = frozenset({TargetType.PHONE})

    def __init__(self, max_results: int = 8, request_timeout: float = 10.0) -> None:
        self.max_results = max(1, min(max_results, 25))
        self.request_timeout = request_timeout
        self.headers = {
            "User-Agent": "Scry-OSINT/0.2 (+passive public-web verification)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.5",
        }

    @staticmethod
    def _variants(target: Target) -> list[str]:
        raw = {
            target.canonical,
            target.canonical.removeprefix("+"),
            str(target.attributes.get("international", "")),
            str(target.attributes.get("national", "")),
        }
        variants = {value.strip() for value in raw if value and value.strip()}
        return sorted(variants, key=len, reverse=True)

    @staticmethod
    def _digits(value: str) -> str:
        return re.sub(r"\D", "", value)

    async def _search(self, client: httpx.AsyncClient, query: str) -> list[SearchHit]:
        url = "https://www.bing.com/search?" + urlencode({"q": query, "format": "rss", "count": self.max_results})
        response = await client.get(url)
        response.raise_for_status()
        root = ElementTree.fromstring(response.content)
        hits: list[SearchHit] = []
        for item in root.findall(".//item"):
            title = (item.findtext("title") or "Untitled result").strip()
            link = (item.findtext("link") or "").strip()
            snippet = (item.findtext("description") or "").strip()
            if link.startswith(("http://", "https://")):
                hits.append(SearchHit(title=title, url=link, snippet=snippet, query=query))
            if len(hits) >= self.max_results:
                break
        return hits

    async def _verify(
        self,
        client: httpx.AsyncClient,
        hit: SearchHit,
        variants: list[str],
    ) -> Evidence | None:
        hostname = urlparse(hit.url).hostname or "public web"
        variant_digits = {variant: self._digits(variant) for variant in variants}

        try:
            response = await client.get(hit.url, follow_redirects=True)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if "text/html" not in content_type and "text/plain" not in content_type:
                raise ValueError(f"Unsupported public content type: {content_type or 'unknown'}")

            if "text/html" in content_type:
                soup = BeautifulSoup(response.text, "html.parser")
                for element in soup(["script", "style", "noscript"]):
                    element.decompose()
                visible_text = soup.get_text(" ", strip=True)
            else:
                visible_text = response.text

            visible_digits = self._digits(visible_text)
            matched = [variant for variant, digits in variant_digits.items() if digits and digits in visible_digits]
            if matched:
                return Evidence(
                    scanner=self.name,
                    title=hit.title,
                    status=EvidenceStatus.FOUND,
                    confidence=0.95,
                    summary=f"Verified an exact phone-number reference on {hostname}.",
                    source=hostname,
                    url=str(response.url),
                    data={
                        "verification": "page_content",
                        "matched_variants": matched,
                        "search_query": hit.query,
                        "snippet": BeautifulSoup(hit.snippet, "html.parser").get_text(" ", strip=True),
                        "checked_at": datetime.now(UTC).isoformat(),
                    },
                )

            # Bing can return unrelated results even for quoted searches.
            # Discard any page where the number is not actually present.
            return None
        except Exception as exc:
            snippet_digits = self._digits(BeautifulSoup(hit.snippet, "html.parser").get_text(" ", strip=True))
            snippet_matches = [variant for variant, digits in variant_digits.items() if digits and digits in snippet_digits]
            if not snippet_matches:
                return None

            return Evidence(
                scanner=self.name,
                title=hit.title,
                status=EvidenceStatus.INFO,
                confidence=0.55,
                summary=f"Phone number found in a public search snippet on {hostname}; page verification was unavailable.",
                source=hostname,
                url=hit.url,
                data={
                    "verification": "search_snippet",
                    "matched_variants": snippet_matches,
                    "search_query": hit.query,
                    "snippet": BeautifulSoup(hit.snippet, "html.parser").get_text(" ", strip=True),
                    "verification_error": str(exc),
                    "checked_at": datetime.now(UTC).isoformat(),
                },
            )

    async def scan(self, target: Target) -> list[Evidence]:
        variants = self._variants(target)
        queries = [f'"{variant}"' for variant in variants]

        timeout = httpx.Timeout(self.request_timeout)
        async with httpx.AsyncClient(timeout=timeout, headers=self.headers) as client:
            search_groups = await asyncio.gather(
                *(self._search(client, query) for query in queries),
                return_exceptions=True,
            )

            unique: dict[str, SearchHit] = {}
            errors: list[str] = []
            for group in search_groups:
                if isinstance(group, Exception):
                    errors.append(str(group))
                    continue
                for hit in group:
                    unique.setdefault(hit.url, hit)
                    if len(unique) >= self.max_results:
                        break

            if not unique:
                summary = "No public web results were returned for the exact-match searches."
                if errors:
                    summary += " The search provider also returned an error."
                return [Evidence(
                    scanner=self.name,
                    title="Public web search",
                    status=EvidenceStatus.NOT_FOUND if not errors else EvidenceStatus.ERROR,
                    confidence=0.0,
                    summary=summary,
                    source="Bing RSS",
                    data={"queries": queries, "errors": errors},
                )]

            results = await asyncio.gather(
                *(self._verify(client, hit, variants) for hit in unique.values())
            )
            verified = [result for result in results if result is not None]

            if verified:
                return verified

            return [
                Evidence(
                    scanner=self.name,
                    title="Public web search",
                    status=EvidenceStatus.NOT_FOUND,
                    confidence=0.0,
                    summary=(
                        "Search results were returned, but none contained a "
                        "verified exact phone-number match."
                    ),
                    source="Bing RSS",
                    data={
                        "queries": queries,
                        "results_checked": len(unique),
                        "errors": errors,
                    },
                )
            ]
