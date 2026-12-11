# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that a Chess game ends when a king is captured.

chess.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). Moves are made with
board clicks, as a player would make them.
"""

import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_CHESS = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "chess.py")


class _Widget:
    """Accepts any widget call; remembers the last text it was given."""

    def __init__(self, *args, **kwargs):
        self.text = kwargs.get("text", "")

    def config(self, **kwargs):
        if "text" in kwargs:
            self.text = kwargs["text"]

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Frame(_Widget):
    pass


def _load_chess():
    tk = types.ModuleType("tkinter")
    for const in (
        "X",
        "Y",
        "W",
        "S",
        "LEFT",
        "RIGHT",
        "BOTH",
        "END",
        "NORMAL",
        "DISABLED",
        "FLAT",
    ):
        setattr(tk, const, const.lower())
    tk.Canvas = _Widget
    tk.Text = _Widget
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    ttk.Label = _Widget
    ttk.Button = _Widget
    tk.ttk = ttk
    with mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.ttk": ttk}):
        spec = importlib.util.spec_from_file_location("chess_under_test", _CHESS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_MODULE = _load_chess()
_APP = types.SimpleNamespace(
    theme=types.SimpleNamespace(
        colors={"terminal_bg": "#0c0c0c", "terminal_fg": "#cccccc"}
    )
)


def _square(name):
    """Board (row, col) of a square such as "e2"."""
    return 8 - int(name[1]), "abcdefgh".index(name[0])


def _click(game, name):
    row, col = _square(name)
    size = _MODULE.CELL_SIZE
    game._on_click(
        types.SimpleNamespace(x=col * size + size // 2, y=row * size + size // 2)
    )


def _move(game, src, dst):
    _click(game, src)
    _click(game, dst)


def _piece(game, name):
    row, col = _square(name)
    return game._board[row][col]


@pytest.fixture
def won_game():
    """1. e4 f5 2. Qh5 a6 3. Qxe8: White's queen takes the black king."""
    game = _MODULE.Chess(None, _APP)
    for src, dst in (
        ("e2", "e4"),
        ("f7", "f5"),
        ("d1", "h5"),
        ("a7", "a6"),
        ("h5", "e8"),
    ):
        _move(game, src, dst)
    assert _piece(game, "e8") == "Q"
    return game


def test_capturing_the_king_reports_the_winner(won_game):
    assert won_game.status_label.text == "Checkmate! White wins!"


def test_losing_side_cannot_move_after_the_king_is_taken(won_game):
    _move(won_game, "b7", "b6")
    assert _piece(won_game, "b7") == "p"
    assert _piece(won_game, "b6") == ""
    assert len(won_game._move_history) == 5


def test_no_piece_can_be_selected_after_the_king_is_taken(won_game):
    _click(won_game, "b7")
    assert won_game._selected is None
    assert won_game._valid_moves == []


def test_board_and_result_stay_after_further_clicks(won_game):
    board = [row[:] for row in won_game._board]
    for src, dst in (("b7", "b6"), ("e8", "d8"), ("g8", "f6"), ("e4", "e5")):
        _move(won_game, src, dst)
    assert won_game._board == board
    assert won_game.status_label.text == "Checkmate! White wins!"
    assert won_game.turn_label.text != "Turn: Black"


def test_black_win_also_ends_the_game():
    """1. f3 e5 2. g4 Qh4 3. a3 Qxe1: Black's queen takes the white king."""
    game = _MODULE.Chess(None, _APP)
    for src, dst in (
        ("f2", "f3"),
        ("e7", "e5"),
        ("g2", "g4"),
        ("d8", "h4"),
        ("a2", "a3"),
        ("h4", "e1"),
    ):
        _move(game, src, dst)
    assert _piece(game, "e1") == "q"
    assert game.status_label.text == "Checkmate! Black wins!"
    _move(game, "a3", "a4")
    assert _piece(game, "a3") == "P"
    assert _piece(game, "a4") == ""


def test_new_game_can_be_played_after_a_win(won_game):
    won_game._new_game()
    _move(won_game, "e2", "e4")
    assert _piece(won_game, "e4") == "P"
    assert won_game._turn == "black"
    assert won_game.status_label.text == ""
