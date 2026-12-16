# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that Start and Space keep one game loop and the same food."""
import itertools
import types

import pytest

from gui.apps.snake import SnakeGame
from gui.styles import DARK

pytestmark = pytest.mark.gui


def _app(**extra):
    return types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=lambda text: None,
        **extra,
    )


@pytest.fixture
def game(tk_root):
    """A SnakeGame whose after() callbacks are recorded instead of run."""
    tab = SnakeGame(tk_root, _app())
    tab.pending = {}
    ids = itertools.count(1)

    def after(ms, func):
        after_id = f"after#{next(ids)}"
        tab.pending[after_id] = func
        return after_id

    tab.after = after
    tab.after_cancel = lambda after_id: tab.pending.pop(after_id, None)
    return tab


def _space(game):
    game._on_key(types.SimpleNamespace(keysym="space"))


def test_start_schedules_one_loop(game):
    game._start_game()
    assert len(game.pending) == 1


def test_start_during_a_game_keeps_one_loop(game):
    for _ in range(3):
        game._start_game()
    assert len(game.pending) == 1
    game._toggle_pause()
    assert game.pending == {}


def test_resuming_keeps_the_food_in_place(game):
    game._start_game()
    game._food = (29, 19)
    _space(game)
    assert not game._running
    _space(game)
    assert game._running
    assert game._food == (29, 19)


def test_start_after_game_over_begins_a_new_game(game):
    game._start_game()
    game._food = (29, 19)
    game._end_game()
    game._start_game()
    assert game._running
    assert game._score == 0
    assert game._food is not None
    assert len(game.pending) == 1
