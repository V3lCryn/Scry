from __future__ import annotations

import importlib
import inspect
import pkgutil
from collections.abc import Iterable
from dataclasses import dataclass
from types import ModuleType
from typing import Any

import scry.scanners
from scry.scanners.base import Scanner


class PluginError(RuntimeError):
    """Raised when scanner discovery or construction fails."""


@dataclass(slots=True, frozen=True)
class ScannerPlugin:
    name: str
    scanner_class: type[Scanner]
    module: str
    enabled_by_default: bool


def _scanner_modules() -> Iterable[ModuleType]:
    package_path = scry.scanners.__path__
    package_name = scry.scanners.__name__

    for module_info in pkgutil.iter_modules(
        package_path,
        prefix=f"{package_name}.",
    ):
        short_name = module_info.name.rsplit(".", 1)[-1]

        if short_name.startswith("_") or short_name == "base":
            continue

        yield importlib.import_module(module_info.name)


def discover_scanner_plugins() -> list[ScannerPlugin]:
    discovered: dict[str, ScannerPlugin] = {}

    for module in _scanner_modules():
        for _, scanner_class in inspect.getmembers(
            module,
            inspect.isclass,
        ):
            if scanner_class is Scanner:
                continue

            if not issubclass(scanner_class, Scanner):
                continue

            if inspect.isabstract(scanner_class):
                continue

            if scanner_class.__module__ != module.__name__:
                continue

            name = getattr(scanner_class, "name", "").strip()

            if not name:
                raise PluginError(
                    f"Scanner class {scanner_class.__qualname__} "
                    "does not define a non-empty name."
                )

            if name in discovered:
                existing = discovered[name]

                raise PluginError(
                    f"Duplicate scanner name {name!r}: "
                    f"{existing.module} and {module.__name__}."
                )

            discovered[name] = ScannerPlugin(
                name=name,
                scanner_class=scanner_class,
                module=module.__name__,
                enabled_by_default=getattr(
                    scanner_class,
                    "enabled_by_default",
                    True,
                ),
            )

    return sorted(
        discovered.values(),
        key=lambda plugin: plugin.name,
    )


def load_scanners(
    *,
    include_optional: set[str] | None = None,
    scanner_kwargs: dict[str, dict[str, Any]] | None = None,
) -> list[Scanner]:
    include_optional = include_optional or set()
    scanner_kwargs = scanner_kwargs or {}

    scanners: list[Scanner] = []

    for plugin in discover_scanner_plugins():
        if (
            not plugin.enabled_by_default
            and plugin.name not in include_optional
        ):
            continue

        kwargs = scanner_kwargs.get(plugin.name, {})

        try:
            scanner = plugin.scanner_class(**kwargs)
        except TypeError as exc:
            raise PluginError(
                f"Could not initialise scanner {plugin.name!r} "
                f"from {plugin.module}: {exc}"
            ) from exc

        scanners.append(scanner)

    return scanners
