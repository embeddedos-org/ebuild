# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that the end of a Tetris game is shown on the board."""
import types

import pytest

from gui.apps.tetris import GRID_HEIGHT, GRID_WIDTH, Tetris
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
    """A game whose board is full except for one column: no piece fits."""
    tab = Tetris(tk_root, _app())
    tab._start_game()
    tab._grid = [["I"] * (GRID_WIDTH - 1) + [None] for _ in range(GRID_HEIGHT)]
    tab._current, tab._current_type = [[1]], "I"
    tab._current_x, tab._current_y = 0, 0
    yield tab
    tab.on_close()


def _texts(game):
    canvas = game.canvas
    return [
        canvas.itemcget(item, "text")
        for item in canvas.find_all()
        if canvas.type(item) == "text"
    ]


def test_shown_when_the_game_ends_on_a_tick(game):
    game._tick()
    assert game._game_over
    assert _texts(game) == ["GAME OVER"]


def test_shown_when_the_game_ends_on_a_hard_drop(game):
    game._on_key(types.SimpleNamespace(keysym="space"))
    assert game._game_over
    assert _texts(game) == ["GAME OVER"]


def test_gone_in_a_new_game(game):
    game._tick()
    game._start_game()
    assert _texts(game) == []
