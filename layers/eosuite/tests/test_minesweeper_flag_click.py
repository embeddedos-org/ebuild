# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Which mouse clicks place a flag in Minesweeper.

Tk on macOS numbers the right button 2 up to Tk 8.6 and 3 from Tk 9.0.
Control-click is the other secondary click on a Mac. The clicks are sent to a
real canvas; only the platform name and the places of the mines are set by the
tests, and the results are read from the window.
"""
import tkinter as tk

import pytest

pytestmark = pytest.mark.gui

FLAG = "\N{TRIANGULAR FLAG ON POST}"
MINE = "\N{BOMB}"

# Ten mines, as many as the Easy board has: one in the top left corner, and a
# full column that keeps the first click from opening the cells around it.
MINES = [(0, 0)] + [(4, row) for row in range(9)]


@pytest.fixture
def game(tk_root, monkeypatch):
    """Return a function that opens a game as on the given platform."""
    from gui.apps import minesweeper

    windows = []

    def make(platform):
        monkeypatch.setattr("sys.platform", platform)
        monkeypatch.setattr(minesweeper.random, "sample", lambda cells, count: MINES[:count])
        app = type("App", (), {"set_status": lambda self, text: None})()
        # The canvas gets mouse events only in a window that is on the screen.
        window = tk.Toplevel(tk_root)
        windows.append(window)
        board = minesweeper.Minesweeper(window, app)
        board.pack()
        window.update()
        # The mines are placed at the first click: open the bottom right corner.
        _click(board, "<Button-1>", x=238, y=238)
        assert _corner(board) == []
        assert board.status_label.cget("text") == ""
        return board

    yield make
    for window in windows:
        window.destroy()


def _click(board, sequence, x=14, y=14):
    """Click on the board, by default in the middle of the top left cell."""
    board.canvas.event_generate(sequence, x=x, y=y)
    board.update()


def _corner(board):
    """Return the texts drawn in the top left cell, where a mine is."""
    canvas = board.canvas
    items = canvas.find_overlapping(14, 14, 14, 14)
    return [canvas.itemcget(i, "text") for i in items if canvas.type(i) == "text"]


SECONDARY_CLICKS = [
    ("darwin", "<Button-2>"),
    ("darwin", "<Button-3>"),
    ("darwin", "<Control-Button-1>"),
    ("linux", "<Button-3>"),
    ("win32", "<Button-3>"),
]


@pytest.mark.parametrize("platform, sequence", SECONDARY_CLICKS)
def test_secondary_click_places_and_removes_a_flag(game, platform, sequence):
    board = game(platform)

    _click(board, sequence)
    assert _corner(board) == [FLAG]
    assert board.mines_label.cget("text") == "Mines: 9"
    assert board.status_label.cget("text") == ""

    _click(board, sequence)
    assert _corner(board) == []
    assert board.mines_label.cget("text") == "Mines: 10"


@pytest.mark.parametrize("platform", ["darwin", "linux", "win32"])
def test_plain_click_still_opens_the_cell(game, platform):
    board = game(platform)
    _click(board, "<Button-1>")
    assert _corner(board) == [MINE]
    assert board.status_label.cget("text") == "BOOM! Game Over"


@pytest.mark.parametrize("platform", ["linux", "win32"])
def test_other_platforms_keep_their_clicks(game, platform):
    board = game(platform)
    _click(board, "<Button-2>")
    assert _corner(board) == []
    assert board.mines_label.cget("text") == "Mines: 10"
    _click(board, "<Control-Button-1>")
    assert _corner(board) == [MINE]
