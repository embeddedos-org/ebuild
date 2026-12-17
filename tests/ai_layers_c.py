# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Compile and run a small C program against the EAI or ENI layer sources.

``layers/eai`` and ``layers/eni`` have CTest suites of their own, but CI only
runs pytest. Building a harness here puts their regressions in front of CI.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

LAYERS = Path(__file__).resolve().parents[1] / "layers"


def c_compiler():
    return shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")


needs_c_compiler = pytest.mark.skipif(
    c_compiler() is None, reason="no C compiler on PATH")


def build(directory, layer, source=None):
    """Link ``source`` with every library source of ``layer``; return the binary.

    Without ``source`` the layer's own command line program is built.
    """
    root = LAYERS / layer
    sources = [path for path in sorted(root.rglob("*.c"))
               if not {"tests", "cli"} & set(path.relative_to(root).parts)]
    if source is None:
        sources += sorted((root / "cli").rglob("*.c"))
    else:
        harness = Path(directory) / "harness.c"
        harness.write_text(source, encoding="utf-8")
        sources.append(harness)
    includes = sorted({path.parent for path in root.rglob("*.h")}
                      | set(root.glob("*/include")))

    binary = Path(directory) / ("harness.exe" if os.name == "nt" else "harness")
    command = [c_compiler(), *map(str, sources), "-o", str(binary), "-w"]
    for include in includes:
        command += ["-I", str(include)]
    if os.name != "nt":
        command.append("-lm")
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return binary


def run(binary, *args, **kwargs):
    kwargs.setdefault("timeout", 60)
    return subprocess.run([str(binary), *map(str, args)], encoding="utf-8",
                          errors="replace", capture_output=True, **kwargs)
