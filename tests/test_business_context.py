from __future__ import annotations

import asyncio

import httpx

from scry.graph import IntelligenceGraph
from scry.models import EntityType, ScanReport
from scry.phone import parse_phone
from scry.scanners.public_web import PublicWebScanner, SearchHit


HTML = """
<!doctype html>
<html>
<head>
  <title>Example Electrical Contact</title>

  <meta
    property="og:site_name"
    content="Example Electrical"
  >
  <meta
    property="og:title"
    content="Contact Example Electrical"
  >
  <meta
    property="og:image"
    content="https://example.test/logo.png"
  >

  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    "name": "Example Electrical Pty Ltd",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "10 Test Street",
      "addressLocality": "Brisbane",
      "addressRegion": "QLD",
      "postalCode": "4000",
      "addressCountry": "AU"
    },
    "sameAs": [
      "https://www.linkedin.com/company/example-electrical",
      "https://www.facebook.com/exampleelectrical"
    ]
  }
  </script>
</head>
<body>
  <p>Phone: 0416 449 873</p>
  <p>Email: contact@example.test</p>
  <p>ABN: 12 345 678 901</p>
  <p>ACN 123 456 789</p>

  <a href="https://www.instagram.com/exampleelectrical">
    Instagram
  </a>
</body>
</html>
"""


def _verified_result():
    async def run():
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                headers={"content-type": "text/html; charset=utf-8"},
                text=HTML,
                request=request,
            )

        scanner = PublicWebScanner()
        target = parse_phone("0416 449 873", "AU")

        hit = SearchHit(
            title="Example Electrical",
            url="https://example.test/contact",
            snippet="Example Electrical public contact page",
            query='"0416449873"',
        )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
        ) as client:
            return await scanner._verify(
                client,
                hit,
                scanner._variants(target),
            )

    return asyncio.run(run())


def test_extracts_public_business_context() -> None:
    result = _verified_result()

    assert result is not None

    assert result.data["addresses"] == [
        "10 Test Street, Brisbane, QLD, 4000, AU"
    ]

    assert result.data["business_identifiers"] == [
        "ABN 12345678901",
        "ACN 123456789",
    ]

    assert result.data["social_links"] == [
        "https://www.facebook.com/exampleelectrical",
        "https://www.instagram.com/exampleelectrical",
        "https://www.linkedin.com/company/example-electrical",
    ]

    assert result.data["open_graph"] == {
        "site_name": "Example Electrical",
        "title": "Contact Example Electrical",
        "image": "https://example.test/logo.png",
    }


def test_business_context_creates_graph_nodes_and_edges() -> None:
    result = _verified_result()

    assert result is not None

    report = ScanReport(
        target=parse_phone("0416 449 873", "AU"),
        evidence=[result],
    )

    graph = IntelligenceGraph.from_report(report)

    node_types = {
        node.type
        for node in graph.nodes
    }

    assert EntityType.ADDRESS in node_types
    assert EntityType.BUSINESS_ID in node_types
    assert EntityType.SOCIAL_PROFILE in node_types

    relationships = {
        edge.relationship.value
        for edge in graph.edges
    }

    assert "has_address" in relationships
    assert "identified_by" in relationships
    assert "links_to" in relationships


def test_business_context_edges_start_from_website() -> None:
    result = _verified_result()

    assert result is not None

    report = ScanReport(
        target=parse_phone("0416 449 873", "AU"),
        evidence=[result],
    )

    graph = IntelligenceGraph.from_report(report)

    enriched_edges = [
        edge
        for edge in graph.edges
        if edge.relationship.value
        in {"has_address", "identified_by", "links_to"}
    ]

    assert enriched_edges

    assert all(
        edge.source.type is EntityType.WEBSITE
        for edge in enriched_edges
    )
