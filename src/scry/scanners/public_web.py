from __future__ import annotations

import asyncio
import json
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
    enabled_by_default = False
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

    @staticmethod
    def _extract_emails(
        soup: BeautifulSoup,
        visible_text: str,
    ) -> list[str]:
        found: set[str] = set()

        for anchor in soup.select('a[href^="mailto:"]'):
            href = str(anchor.get("href", ""))
            address = href.removeprefix("mailto:").split("?", 1)[0].strip()
            if address:
                found.add(address.lower())

        email_pattern = re.compile(
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
            re.IGNORECASE,
        )
        found.update(
            match.lower()
            for match in email_pattern.findall(visible_text)
        )

        return sorted(found)

    @staticmethod
    def _extract_organisations(soup: BeautifulSoup) -> list[str]:
        organisations: set[str] = set()

        for script in soup.find_all("script", type="application/ld+json"):
            raw = script.string or script.get_text(strip=True)
            if not raw:
                continue

            try:
                payload = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                continue

            queue = payload if isinstance(payload, list) else [payload]

            while queue:
                item = queue.pop()

                if isinstance(item, list):
                    queue.extend(item)
                    continue

                if not isinstance(item, dict):
                    continue

                item_type = item.get("@type")
                types = item_type if isinstance(item_type, list) else [item_type]

                if any(
                    value in {
                        "Organization",
                        "LocalBusiness",
                        "Corporation",
                    }
                    for value in types
                ):
                    name = item.get("name")
                    if isinstance(name, str) and name.strip():
                        organisations.add(name.strip())

                graph = item.get("@graph")
                if isinstance(graph, list):
                    queue.extend(graph)

        return sorted(organisations)

    @staticmethod
    def _json_ld_items(soup: BeautifulSoup) -> list[dict]:
        items: list[dict] = []

        for script in soup.find_all("script", type="application/ld+json"):
            raw = script.string or script.get_text(strip=True)
            if not raw:
                continue

            try:
                payload = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                continue

            queue = payload if isinstance(payload, list) else [payload]

            while queue:
                item = queue.pop()

                if isinstance(item, list):
                    queue.extend(item)
                    continue

                if not isinstance(item, dict):
                    continue

                items.append(item)

                graph = item.get("@graph")
                if isinstance(graph, list):
                    queue.extend(graph)

        return items

    @classmethod
    def _extract_addresses(
        cls,
        soup: BeautifulSoup,
    ) -> list[str]:
        addresses: set[str] = set()

        for item in cls._json_ld_items(soup):
            address = item.get("address")

            if isinstance(address, str) and address.strip():
                addresses.add(address.strip())
                continue

            if not isinstance(address, dict):
                continue

            parts = [
                address.get("streetAddress"),
                address.get("addressLocality"),
                address.get("addressRegion"),
                address.get("postalCode"),
                address.get("addressCountry"),
            ]

            formatted = ", ".join(
                str(part).strip()
                for part in parts
                if part and str(part).strip()
            )

            if formatted:
                addresses.add(formatted)

        return sorted(addresses)

    @staticmethod
    def _extract_business_identifiers(
        visible_text: str,
    ) -> list[str]:
        identifiers: set[str] = set()

        patterns = {
            "ABN": re.compile(
                r"\bABN\s*[:#-]?\s*((?:\d[\s-]*){11})\b",
                re.IGNORECASE,
            ),
            "ACN": re.compile(
                r"\bACN\s*[:#-]?\s*((?:\d[\s-]*){9})\b",
                re.IGNORECASE,
            ),
        }

        for label, pattern in patterns.items():
            for match in pattern.findall(visible_text):
                digits = re.sub(r"\D", "", match)
                identifiers.add(f"{label} {digits}")

        return sorted(identifiers)

    @classmethod
    def _extract_social_links(
        cls,
        soup: BeautifulSoup,
    ) -> list[str]:
        social_hosts = (
            "facebook.com",
            "instagram.com",
            "linkedin.com",
            "youtube.com",
            "youtu.be",
            "x.com",
            "twitter.com",
            "tiktok.com",
        )

        links: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            href = str(anchor.get("href", "")).strip()
            host = (urlparse(href).hostname or "").lower()

            if any(
                host == social_host
                or host.endswith(f".{social_host}")
                for social_host in social_hosts
            ):
                links.add(href)

        for item in cls._json_ld_items(soup):
            same_as = item.get("sameAs")

            if isinstance(same_as, str):
                same_as = [same_as]

            if not isinstance(same_as, list):
                continue

            for value in same_as:
                if not isinstance(value, str):
                    continue

                host = (urlparse(value).hostname or "").lower()

                if any(
                    host == social_host
                    or host.endswith(f".{social_host}")
                    for social_host in social_hosts
                ):
                    links.add(value.strip())

        return sorted(link for link in links if link)

    @staticmethod
    def _extract_open_graph(
        soup: BeautifulSoup,
    ) -> dict[str, str | None]:
        def content(property_name: str) -> str | None:
            tag = soup.find(
                "meta",
                attrs={"property": property_name},
            )

            if not tag:
                return None

            value = str(tag.get("content", "")).strip()
            return value or None

        return {
            "site_name": content("og:site_name"),
            "title": content("og:title"),
            "image": content("og:image"),
        }

    @staticmethod
    def _classify_source(hostname: str, url: str) -> str:
        host = hostname.lower()
        path = urlparse(url).path.lower()

        if host.endswith(".gov.au") or ".gov." in host:
            return "government"

        if host in {"github.com", "gitlab.com", "bitbucket.org"}:
            return "source_code"

        if path.endswith(".pdf"):
            return "document"

        if any(
            token in host
            for token in (
                "facebook.",
                "instagram.",
                "linkedin.",
                "x.com",
            )
        ):
            return "social"

        return "public_web"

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

                page_title = (
                    soup.title.get_text(" ", strip=True)
                    if soup.title
                    else hit.title
                )

                description_tag = soup.find(
                    "meta",
                    attrs={"name": "description"},
                )
                page_description = (
                    str(description_tag.get("content", "")).strip()
                    if description_tag
                    else None
                )

                # Extract structured context before removing scripts.
                organisations = self._extract_organisations(soup)
                addresses = self._extract_addresses(soup)
                social_links = self._extract_social_links(soup)
                open_graph = self._extract_open_graph(soup)

                for element in soup(["script", "style", "noscript"]):
                    element.decompose()

                visible_text = soup.get_text(" ", strip=True)
                public_emails = self._extract_emails(
                    soup,
                    visible_text,
                )
                business_identifiers = (
                    self._extract_business_identifiers(visible_text)
                )
            else:
                page_title = hit.title
                page_description = None
                visible_text = response.text
                public_emails = []
                organisations = []
                addresses = []
                business_identifiers = []
                social_links = []
                open_graph = {
                    "site_name": None,
                    "title": None,
                    "image": None,
                }

            visible_digits = self._digits(visible_text)
            matched = [variant for variant, digits in variant_digits.items() if digits and digits in visible_digits]
            if matched:
                final_url = str(response.url)

                return Evidence(
                    scanner=self.name,
                    title=page_title,
                    status=EvidenceStatus.FOUND,
                    confidence=0.95,
                    summary=(
                        "Verified an exact phone-number reference "
                        f"on {hostname}."
                    ),
                    source=hostname,
                    url=final_url,
                    data={
                        "verification": "page_content",
                        "matched_variants": matched,
                        "search_query": hit.query,
                        "source_type": self._classify_source(
                            hostname,
                            final_url,
                        ),
                        "page_title": page_title,
                        "page_description": page_description,
                        "public_emails": public_emails,
                        "organisations": organisations,
                        "addresses": addresses,
                        "business_identifiers": business_identifiers,
                        "social_links": social_links,
                        "open_graph": open_graph,
                        "snippet": BeautifulSoup(
                            hit.snippet,
                            "html.parser",
                        ).get_text(" ", strip=True),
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
