# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for pressing New Game in Tetris while a game is running.

tetris.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). The stand-in records
the callbacks scheduled with ``after()``, so a test can see whether the
game loop is still running and fire its ticks by hand.
"""
import importlib.util
import os
import sys
import types
from unittest import mock

_TETRIS = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "tetris.py")


class _Widget:
    """Accepts any widget call and does nothing."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Frame(_Widget):
    """Base frame that records the callbacks scheduled with after()."""

    def __init__(self, *args, **kwargs):
        self.pending = {}
        self._next_id = 0

    def after(self, ms, func):
        self._next_id += 1
        after_id = f"after#{self._next_id}"
        self.pending[after_id] = func
        return after_id

    def after_cancel(self, after_id):
        self.pending.pop(after_id, None)

    def run_pending(self):
        """Fire every callback scheduled so far, as Tk's event loop would."""
        due, self.pending = self.pending, {}
        for func in due.values():
            func()


def _load_tetris():
    tk = types.ModuleType("tkinter")
    for const in ("X", "Y", "W", "LEFT", "RIGHT", "BOTH"):
        setattr(tk, const, const.lower())
    tk.Canvas = _Widget
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    ttk.Label = _Widget
    ttk.Button = _Widget
    tk.ttk = ttk
    with mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.ttk": ttk}):
        spec = importlib.util.spec_from_file_location("tetris_under_test", _TETRIS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def _make():
    return _load_tetris().Tetris(None, None)


def test_new_game_during_a_game_keeps_one_game_loop():
    t = _make()
    t._start_game()
    t._start_game()
    assert len(t.pending) == 1, "each New Game must replace the game loop, not add one"


def test_piece_falls_one_row_per_tick_after_new_game():
    t = _make()
    t._start_game()
    for _ in range(3):
        t._start_game()
    y = t._current_y
    t.run_pending()
    assert t._current_y == y + 1
    t.run_pending()
    assert t._current_y == y + 2


def test_new_game_after_some_ticks_keeps_one_game_loop():
    t = _make()
    t._start_game()
    t.run_pending()
    t.run_pending()
    t._start_game()
    assert len(t.pending) == 1
    t.run_pending()
    assert len(t.pending) == 1


def test_new_game_resets_the_board():
    t = _make()
    t._start_game()
    t._score = 1234
    t._grid[-1][0] = "I"
    t._start_game()
    assert t._score == 0
    assert all(cell is None for row in t._grid for cell in row)
    assert t._running is True


def test_new_game_after_game_over_starts_one_game_loop():
    t = _make()
    t._start_game()
    t._running = False
    t._game_over = True
    t.run_pending()  # the finished game's last tick does nothing
    assert t.pending == {}
    t._start_game()
    assert t._running is True
    assert len(t.pending) == 1
