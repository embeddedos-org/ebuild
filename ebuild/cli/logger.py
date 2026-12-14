# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Structured logging with colored output for build status."""

from __future__ import annotations

import sys
from enum import Enum


class Color(Enum):
    """ANSI escape sequences used to colour log prefixes."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GRAY = "\033[90m"


def _supports_color() -> bool:
    """Check if the terminal supports ANSI color codes."""
    if not hasattr(sys.stdout, "isatty"):
        return False
    return sys.stdout.isatty()


_COLOR_ENABLED = _supports_color()


def _fmt(text: str, color: Color) -> str:
    if not _COLOR_ENABLED:
        return text
    return f"{color.value}{text}{Color.RESET.value}"


def enable_color(enabled: bool = True) -> None:
    """Force coloured output on or off, overriding the stdout TTY check."""
    global _COLOR_ENABLED
    _COLOR_ENABLED = enabled


class Logger:
    """Build logger with colored, structured output."""

    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose

    def info(self, msg: str) -> None:
        """Print *msg* to stdout with an ``[info]`` prefix."""
        prefix = _fmt("[info]", Color.BLUE)
        print(f"{prefix} {msg}")

    def success(self, msg: str) -> None:
        """Print *msg* to stdout with an ``[ok]`` prefix."""
        prefix = _fmt("[ok]", Color.GREEN)
        print(f"{prefix} {msg}")

    def warning(self, msg: str) -> None:
        """Print *msg* to stderr with a ``[warn]`` prefix."""
        prefix = _fmt("[warn]", Color.YELLOW)
        print(f"{prefix} {msg}", file=sys.stderr)

    def error(self, msg: str) -> None:
        """Print *msg* to stderr with an ``[error]`` prefix."""
        prefix = _fmt("[error]", Color.RED)
        print(f"{prefix} {msg}", file=sys.stderr)

    def debug(self, msg: str) -> None:
        """Print *msg* to stdout with a ``[debug]`` prefix, only when verbose."""
        if self.verbose:
            prefix = _fmt("[debug]", Color.GRAY)
            print(f"{prefix} {msg}")

    def step(self, msg: str) -> None:
        """Print *msg* to stdout, indented, as a progress step."""
        arrow = _fmt("", Color.CYAN)
        print(f"  {arrow} {msg}")

    def header(self, msg: str) -> None:
        """Print a blank line, then ``=== msg ===`` in bold, to stdout."""
        line = _fmt(f"=== {msg} ===", Color.BOLD)
        print(f"\n{line}")

    def build_status(self, target: str, status: str) -> None:
        """Print ``[status] target``; green when *status* is ``OK``, else red."""
        tag = _fmt(f"[{status}]", Color.GREEN if status == "OK" else Color.RED)
        name = _fmt(target, Color.BOLD)
        print(f"  {tag} {name}")
