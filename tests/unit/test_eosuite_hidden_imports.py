# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Every EoSuite tool opened by name must be packaged on every platform.

MainWindow imports a tool with importlib when its menu entry is used, so
PyInstaller cannot see the import and needs it listed. The Linux and macOS
scripts lacked six tools that EoSuite.spec, used on Windows, lists: in those
packages their menu entries could only fail with "No module named ...".
"""

import re
from pathlib import Path

import pytest

EOSUITE = Path(__file__).resolve().parents[2] / "layers" / "eosuite"


def _tools_opened_by_name():
    source = (EOSUITE / "gui" / "main_window.py").read_text(encoding="utf-8")
    return set(re.findall(r'"(gui\.apps\.\w+)"', source))


def _listed(name):
    text = (EOSUITE / name).read_text(encoding="utf-8")
    if name.endswith(".spec"):
        return set(re.findall(r"'(gui\.apps\.\w+)'", text))
    return set(re.findall(r"--hidden-import (gui\.apps\.\w+)", text))


@pytest.mark.parametrize("name", ["EoSuite.spec", "build_linux.sh", "build_macos.sh"])
def test_the_package_lists_every_tool(name):
    tools = _tools_opened_by_name()
    assert "gui.apps.chess" in tools
    assert tools - _listed(name) == set()
