# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Structured logging with colored output for build status."""

from __future__ import annotations

import sys
from enum import Enum


class Color(Enum):
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GRAY = "\033[90m"


def _supports_color(stream) -> bool:
    """Check if *stream* is a terminal, which supports ANSI color codes."""
    if not hasattr(stream, "isatty"):
        return False
    return stream.isatty()


# Decided per stream: either can be redirected while the other is a terminal.
_COLOR_ENABLED = _supports_color(sys.stdout)
_STDERR_COLOR_ENABLED = _supports_color(sys.stderr)


def _fmt(text: str, color: Color, stderr: bool = False) -> str:
    if not (_STDERR_COLOR_ENABLED if stderr else _COLOR_ENABLED):
        return text
    return f"{color.value}{text}{Color.RESET.value}"


def enable_color(enabled: bool = True) -> None:
    global _COLOR_ENABLED, _STDERR_COLOR_ENABLED
    _COLOR_ENABLED = _STDERR_COLOR_ENABLED = enabled


class Logger:
    """Build logger with colored, structured output."""

    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose

    def info(self, msg: str) -> None:
        prefix = _fmt("[info]", Color.BLUE)
        print(f"{prefix} {msg}")

    def success(self, msg: str) -> None:
        prefix = _fmt("[ok]", Color.GREEN)
        print(f"{prefix} {msg}")

    def warning(self, msg: str) -> None:
        prefix = _fmt("[warn]", Color.YELLOW, stderr=True)
        print(f"{prefix} {msg}", file=sys.stderr)

    def error(self, msg: str) -> None:
        prefix = _fmt("[error]", Color.RED, stderr=True)
        print(f"{prefix} {msg}", file=sys.stderr)

    def debug(self, msg: str) -> None:
        if self.verbose:
            prefix = _fmt("[debug]", Color.GRAY)
            print(f"{prefix} {msg}")

    def step(self, msg: str) -> None:
        arrow = _fmt("", Color.CYAN)
        print(f"  {arrow} {msg}")

    def header(self, msg: str) -> None:
        line = _fmt(f"=== {msg} ===", Color.BOLD)
        print(f"\n{line}")

    def build_status(self, target: str, status: str) -> None:
        tag = _fmt(f"[{status}]", Color.GREEN if status == "OK" else Color.RED)
        name = _fmt(target, Color.BOLD)
        print(f"  {tag} {name}")
