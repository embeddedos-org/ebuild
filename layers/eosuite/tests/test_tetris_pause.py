# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for pausing and resuming Tetris with the P key.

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

import pytest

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


@pytest.fixture
def game():
    module = _load_tetris()
    t = module.Tetris(None, None)
    t._start_game()
    return t


def _press(t, key):
    t._on_key(types.SimpleNamespace(keysym=key))


def test_p_pauses_a_running_game(game):
    _press(game, "p")
    assert game._running is False
    assert game.pending == {}, "a paused game must not keep a tick scheduled"


def test_p_resumes_a_paused_game(game):
    _press(game, "p")
    _press(game, "p")
    assert game._running is True
    assert len(game.pending) == 1


def test_resumed_game_keeps_falling(game):
    _press(game, "p")
    _press(game, "p")
    y = game._current_y
    game.run_pending()
    assert game._current_y == y + 1


def test_pause_and_resume_leave_one_game_loop(game):
    # A quick pause/resume, before the tick scheduled by the running game
    # fires, must not leave two loops running (pieces falling twice as fast).
    for _ in range(3):
        _press(game, "p")
        _press(game, "p")
    assert len(game.pending) == 1
    game.run_pending()
    assert len(game.pending) == 1


def test_paused_game_ignores_moves(game):
    _press(game, "p")
    x = game._current_x
    _press(game, "Left")
    _press(game, "Right")
    _press(game, "Right")
    assert game._current_x == x


def test_p_does_not_restart_a_finished_game(game):
    game._running = False
    game._game_over = True
    game.pending.clear()
    _press(game, "p")
    assert game._running is False
    assert game.pending == {}


def test_p_before_the_first_game_does_nothing():
    t = _load_tetris().Tetris(None, None)
    _press(t, "p")
    assert t._running is False
    assert t.pending == {}
