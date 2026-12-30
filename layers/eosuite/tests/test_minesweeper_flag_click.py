# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Which mouse clicks place a flag in Minesweeper.

Tk on macOS numbers the right button 2 up to Tk 8.6 and 3 from Tk 9.0.
Control-click is the other secondary click on a Mac. The clicks are sent to a
real canvas; only the platform name is set by the tests.
"""
import tkinter as tk

import pytest

pytestmark = pytest.mark.gui


@pytest.fixture
def game(tk_root, monkeypatch):
    """Return a function that opens a game as on the given platform."""
    from gui.apps import minesweeper

    windows = []

    def make(platform):
        monkeypatch.setattr("sys.platform", platform)
        app = type("App", (), {"set_status": lambda self, text: None})()
        # The canvas gets mouse events only in a window that is on the screen.
        window = tk.Toplevel(tk_root)
        windows.append(window)
        board = minesweeper.Minesweeper(window, app)
        board.pack()
        window.update()
        # One mine in the top left corner; the first click is already done.
        board._grid = [[0] * 9 for _ in range(9)]
        board._grid[0][0] = -1
        board._grid[0][1] = board._grid[1][0] = board._grid[1][1] = 1
        board._first_click = False
        return board

    yield make
    for window in windows:
        window.destroy()


def _click(board, sequence):
    """Click in the middle of the top left cell, where the mine is."""
    board.canvas.event_generate(sequence, x=14, y=14)
    board.update()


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
    assert board._flagged[0][0] is True
    assert board.mines_label.cget("text") == "Mines: 9"
    assert board._revealed[0][0] is False
    assert board._game_over is False

    _click(board, sequence)
    assert board._flagged[0][0] is False
    assert board.mines_label.cget("text") == "Mines: 10"


@pytest.mark.parametrize("platform", ["darwin", "linux", "win32"])
def test_plain_click_still_opens_the_cell(game, platform):
    board = game(platform)
    _click(board, "<Button-1>")
    assert board._revealed[0][0] is True
    assert board._game_over is True


@pytest.mark.parametrize("platform", ["linux", "win32"])
def test_other_platforms_keep_their_clicks(game, platform):
    board = game(platform)
    _click(board, "<Button-2>")
    assert board._flagged[0][0] is False
    assert board._revealed[0][0] is False
    _click(board, "<Control-Button-1>")
    assert board._revealed[0][0] is True
