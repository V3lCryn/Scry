from __future__ import annotations

from scry.plugins import discover_scanner_plugins, load_scanners
from scry.scanners.public_web import PublicWebScanner


def test_discovers_builtin_scanners() -> None:
    plugins = discover_scanner_plugins()
    names = {plugin.name for plugin in plugins}

    assert "phone_metadata" in names
    assert "public_search_queries" in names
    assert "public_web" in names


def test_optional_scanner_is_disabled_by_default() -> None:
    scanners = load_scanners()
    names = {scanner.name for scanner in scanners}

    assert "phone_metadata" in names
    assert "public_search_queries" in names
    assert "public_web" not in names


def test_optional_scanner_can_be_enabled() -> None:
    scanners = load_scanners(
        include_optional={"public_web"},
        scanner_kwargs={
            "public_web": {
                "max_results": 13,
            }
        },
    )

    public_web = next(
        scanner
        for scanner in scanners
        if scanner.name == "public_web"
    )

    assert isinstance(public_web, PublicWebScanner)
    assert public_web.max_results == 13


def test_plugins_are_loaded_in_stable_name_order() -> None:
    scanners = load_scanners(
        include_optional={"public_web"},
    )

    names = [scanner.name for scanner in scanners]

    assert names == sorted(names)
