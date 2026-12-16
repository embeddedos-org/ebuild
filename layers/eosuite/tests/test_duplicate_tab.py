# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that "Duplicate Tab" knows every tool the menus can open."""
import importlib
import types

import pytest

from gui.main_window import MainWindow

pytestmark = pytest.mark.gui


def _all_tools():
    """(module, class, title) of every open_* command, without opening any."""
    found = []
    window = MainWindow.__new__(MainWindow)
    window._open_tool_tab = lambda *tool: found.append(tool)
    for name in dir(MainWindow):
        if name.startswith("open_") and name not in ("open_settings", "open_help"):
            getattr(window, name)()
    return found


class _Notebook:
    def __init__(self, title):
        self.title = title
        self.added = []

    def tabs(self):
        return ["tab"]

    def tab(self, tab_id, option):
        return self.title

    def add(self, tab, text):
        self.added.append((tab, text))

    def select(self, tab):
        pass


@pytest.mark.parametrize("module, cls, title", _all_tools())
def test_every_tool_can_be_duplicated(monkeypatch, module, cls, title):
    window = MainWindow.__new__(MainWindow)
    window.content = None
    window.notebook = _Notebook(title)
    window.split_mgr = types.SimpleNamespace(
        get_active_notebook=lambda: window.notebook
    )
    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda path: types.SimpleNamespace(**{cls: lambda parent, app: (path, cls)}),
    )
    window._duplicate_tab(0)
    assert window.notebook.added == [((module, cls), f"{title} (2)")]
