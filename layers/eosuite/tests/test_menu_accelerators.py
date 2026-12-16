# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that the shortcuts shown in the menus are the ones that are bound."""
import tkinter as tk
import types

import pytest

from gui import main_window
from gui.main_window import MainWindow
from gui.styles import DARK

pytestmark = pytest.mark.gui

COMMANDS = ("toggle_view", "toggle_toolbar", "start_local_terminal", "new_session",
            "_toggle_fullscreen")


class _Root:
    """Records the key bindings and the menu bar of a MainWindow."""

    def __init__(self):
        self.bound = {}

    def bind(self, sequence, callback):
        self.bound[sequence] = callback

    def config(self, menu):
        self.menu = menu


@pytest.fixture
def window(tk_root, monkeypatch):
    win = MainWindow.__new__(MainWindow)
    win.root = _Root()
    win.theme = types.SimpleNamespace(colors=DARK)
    win.called = []
    for name in COMMANDS:
        setattr(win, name, lambda name=name: win.called.append(name))
    menu_class = tk.Menu
    monkeypatch.setattr(
        main_window.tk, "Menu",
        lambda parent, **kw: menu_class(tk_root if parent is win.root else parent, **kw),
    )
    win._build_menu()
    win._bind_shortcuts()
    return win


def _entries(menu):
    """Every (menu, index) that shows a shortcut."""
    for index in range(menu.index("end") + 1):
        kind = menu.type(index)
        if kind == "cascade":
            yield from _entries(menu.nametowidget(menu.entrycget(index, "menu")))
        elif kind == "command" and menu.entrycget(index, "accelerator"):
            yield menu, index


def _sequence(accelerator):
    *modifiers, key = accelerator.replace("Ctrl", "Control").split("+")
    if len(key) == 1 and "Shift" not in modifiers:
        key = key.lower()
    return "<" + "-".join(modifiers + [key]) + ">"


def test_menu_entry_and_its_shortcut_do_the_same(window):
    checked = []
    for menu, index in _entries(window.root.menu):
        accelerator = menu.entrycget(index, "accelerator")
        if accelerator == "Alt+F4":  # handled by the window manager
            continue
        menu.invoke(index)
        window.root.bound[_sequence(accelerator)](None)
        label = menu.entrycget(index, "label")
        assert window.called[-1] == window.called[-2], (label, accelerator)
        checked.append(label)
    assert "Toggle Toolbar" in checked
