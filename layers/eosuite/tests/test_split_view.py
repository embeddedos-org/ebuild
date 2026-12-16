# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that splitting the view moves the open tabs into the panes."""
import types
from tkinter import ttk

import pytest

from gui import split_manager
from gui.main_window import MainWindow
from gui.split_manager import SplitManager
from gui.styles import DARK

pytestmark = pytest.mark.gui


@pytest.fixture
def window(tk_root):
    """A MainWindow with only the parts that hold tabs, on the hidden test root."""
    win = MainWindow.__new__(MainWindow)
    win.root = tk_root
    win.theme = types.SimpleNamespace(colors=dict(DARK), is_dark=True)
    win.set_status = lambda text: None
    win.content = ttk.Frame(tk_root)
    win.notebook = ttk.Notebook(win.content)
    win.notebook.pack(fill="both", expand=True)
    win.split_mgr = SplitManager(win.content, win)
    win.open_dice()
    win.open_chess()
    win.open_minesweeper()
    yield win
    win.content.destroy()


def _titles(notebook):
    return [notebook.tab(tab, "text").split()[-1] for tab in notebook.tabs()]


@pytest.mark.parametrize(
    "layout, expected",
    [
        ("layout_h2", [["Dice"], ["Chess", "Minesweeper"]]),
        ("layout_v2", [["Dice"], ["Chess", "Minesweeper"]]),
        ("layout_quad", [["Dice"], ["Chess"], ["Minesweeper"], []]),
    ],
)
def test_quick_split_and_back(window, layout, expected):
    getattr(window.split_mgr, layout)()
    assert [_titles(nb) for nb in window.split_mgr.notebooks] == expected
    assert window.notebook.winfo_manager() == ""
    window.split_mgr.layout_single()
    assert _titles(window.notebook) == ["Dice", "Chess", "Minesweeper"]
    assert window.notebook.winfo_manager() == "pack"


@pytest.mark.parametrize(
    "layout, labels",
    [
        ("h2", ["Left Pane", "Right Pane"]),
        ("v2", ["Top Pane", "Bottom Pane"]),
        ("quad", ["Top-Left", "Top-Right", "Bottom-Left", "Bottom-Right"]),
    ],
)
def test_split_with_dialog(window, monkeypatch, layout, labels):
    chosen = types.SimpleNamespace(result={0: labels[0], 1: labels[1], 2: labels[0]})
    monkeypatch.setattr(split_manager, "SplitAssignDialog", lambda *args: chosen)
    window.split_mgr._split_with_dialog(layout)
    panes = [_titles(nb) for nb in window.split_mgr.notebooks]
    assert sorted(sum(panes, [])) == ["Chess", "Dice", "Minesweeper"]
    assert window.notebook.winfo_manager() == ""


def test_moved_tabs_are_stacked_above_the_panes(window):
    window.split_mgr.layout_h2()
    # "winfo children" lists siblings from the bottom of the stack to the top.
    tk = window.root.tk
    order = [str(w) for w in tk.splitlist(tk.call("winfo", "children", window.content))]
    panes = order.index(str(window.split_mgr.paned))
    for notebook in window.split_mgr.notebooks:
        for tab in notebook.tabs():
            assert order.index(tab) > panes


def test_tool_opened_while_split_goes_to_a_pane(window):
    window.split_mgr.layout_h2()
    window.open_tetris()
    assert window.notebook.tabs() == ()
    assert "Tetris" in _titles(window.split_mgr.notebooks[0])


def test_open_tool_is_focused_not_opened_twice_while_split(window):
    window.split_mgr.layout_h2()
    window.open_minesweeper()
    left, right = window.split_mgr.notebooks
    assert (_titles(left) + _titles(right)).count("Minesweeper") == 1
    assert right.tab(right.select(), "text").endswith("Minesweeper")


def test_move_tab_between_panes(window):
    window.split_mgr.layout_h2()
    left, right = window.split_mgr.notebooks
    window.split_mgr._move_tab(right, 0, left)
    assert _titles(left) == ["Dice", "Chess"]
    assert _titles(right) == ["Minesweeper"]
