from __future__ import annotations

import asyncio

import httpx

from scry.phone import parse_phone
from scry.scanners.public_web import PublicWebScanner, SearchHit


HTML = """
<!doctype html>
<html>
<head>
  <title>Example Plumbing Contact</title>
  <meta
    name="description"
    content="Public contact page for Example Plumbing"
  >
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    "name": "Example Plumbing Pty Ltd"
  }
  </script>
</head>
<body>
  <h1>Example Plumbing</h1>
  <p>Phone: 0416 449 873</p>
  <p>Email: contact@example.com</p>
  <a href="mailto:service@example.com">Email us</a>
</body>
</html>
"""


def test_verified_page_extracts_public_context() -> None:
    async def run_test():
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/html; charset=utf-8"},
                text=HTML,
                request=request,
            )

        scanner = PublicWebScanner()
        target = parse_phone("0416 449 873", "AU")

        hit = SearchHit(
            title="Example Plumbing",
            url="https://example.test/contact",
            snippet="Example Plumbing contact page",
            query='"0416449873"',
        )

        transport = httpx.MockTransport(handler)

        async with httpx.AsyncClient(transport=transport) as client:
            result = await scanner._verify(
                client,
                hit,
                scanner._variants(target),
            )

        assert result is not None
        assert result.status.value == "found"
        assert result.confidence == 0.95
        assert result.data["verification"] == "page_content"
        assert result.data["source_type"] == "public_web"
        assert result.data["page_title"] == "Example Plumbing Contact"
        assert result.data["page_description"] == (
            "Public contact page for Example Plumbing"
        )
        assert result.data["public_emails"] == [
            "contact@example.com",
            "service@example.com",
        ]
        assert result.data["organisations"] == [
            "Example Plumbing Pty Ltd"
        ]
        assert "0416449873" in result.data["matched_variants"]

    asyncio.run(run_test())


def test_unrelated_page_is_discarded() -> None:
    async def run_test():
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/html; charset=utf-8"},
                text="<html><body>No matching number here.</body></html>",
                request=request,
            )

        scanner = PublicWebScanner()
        target = parse_phone("0416 449 873", "AU")

        hit = SearchHit(
            title="Unrelated page",
            url="https://example.test/unrelated",
            snippet="No phone number in this snippet.",
            query='"0416449873"',
        )

        transport = httpx.MockTransport(handler)

        async with httpx.AsyncClient(transport=transport) as client:
            result = await scanner._verify(
                client,
                hit,
                scanner._variants(target),
            )

        assert result is None

    asyncio.run(run_test())
