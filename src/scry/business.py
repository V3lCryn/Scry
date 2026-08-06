from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup


def json_ld_items(soup: BeautifulSoup) -> list[dict]:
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


def extract_addresses(soup: BeautifulSoup) -> list[str]:
    addresses: set[str] = set()

    for item in json_ld_items(soup):
        address = item.get("address")

        if isinstance(address, str):
            address = address.strip()

            if address:
                addresses.add(address)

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


def extract_business_identifiers(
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

            if digits:
                identifiers.add(f"{label} {digits}")

    return sorted(identifiers)


def extract_social_links(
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

    def is_social(url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()

        return any(
            host == social_host
            or host.endswith(f".{social_host}")
            for social_host in social_hosts
        )

    for anchor in soup.find_all("a", href=True):
        href = str(anchor.get("href", "")).strip()

        if href and is_social(href):
            links.add(href)

    for item in json_ld_items(soup):
        same_as = item.get("sameAs")

        if isinstance(same_as, str):
            same_as = [same_as]

        if not isinstance(same_as, list):
            continue

        for value in same_as:
            if not isinstance(value, str):
                continue

            value = value.strip()

            if value and is_social(value):
                links.add(value)

    return sorted(links)


def extract_open_graph(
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
