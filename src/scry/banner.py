from __future__ import annotations

import platform

from rich.console import Console
from rich.text import Text

from . import __version__

BANNER = r"""
 ███████╗ ██████╗██████╗ ██╗   ██╗
 ██╔════╝██╔════╝██╔══██╗╚██╗ ██╔╝
 ███████╗██║     ██████╔╝ ╚████╔╝
 ╚════██║██║     ██╔══██╗  ╚██╔╝
 ███████║╚██████╗██║  ██║   ██║
 ╚══════╝ ╚═════╝╚═╝  ╚═╝   ╚═╝
""".strip("\n")


def print_banner(console: Console, plugin_count: int) -> None:
    console.print(Text(BANNER, style="bold cyan"))
    console.print("[bold] Search • Correlate • Report • Yield Intelligence[/bold]")
    console.print(
        f" [dim]v{__version__}[/dim]   "
        f"[dim]Plugins: {plugin_count}[/dim]   "
        f"[dim]Python: {platform.python_version()}[/dim]\n"
    )
