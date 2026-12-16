# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that leaving EoSuite closes the open tabs first."""
import types
from tkinter import ttk

import pytest

from gui import main_window
from gui.main_window import MainWindow

pytestmark = pytest.mark.gui


class _Tab(ttk.Frame):
    def __init__(self, parent, name, log, fail=False):
        super().__init__(parent)
        self._report = (name, log, fail)

    def on_close(self):
        name, log, fail = self._report
        log.append(name)
        if fail:
            raise RuntimeError("cannot close")


@pytest.fixture
def window(tk_root):
    log = []
    content = ttk.Frame(tk_root)
    win = MainWindow.__new__(MainWindow)
    win.log = log
    win.root = types.SimpleNamespace(destroy=lambda: log.append("destroy"))
    win.notebook = ttk.Notebook(content)
    pane = ttk.Notebook(content)
    win.split_mgr = types.SimpleNamespace(notebooks=[pane])
    win.notebook.add(ttk.Frame(win.notebook), text="Home")
    win.notebook.add(_Tab(win.notebook, "broken", log, fail=True), text="broken")
    win.notebook.add(_Tab(win.notebook, "tunnel", log), text="tunnel")
    pane.add(_Tab(pane, "terminal", log), text="terminal")
    yield win
    content.destroy()


def test_exit_closes_every_tab_then_the_window(window, monkeypatch):
    monkeypatch.setattr(main_window.messagebox, "askokcancel", lambda *a: True)
    window.exit_app()
    assert window.log == ["broken", "tunnel", "terminal", "destroy"]


def test_cancelled_exit_closes_nothing(window, monkeypatch):
    monkeypatch.setattr(main_window.messagebox, "askokcancel", lambda *a: False)
    window.exit_app()
    assert window.log == []
