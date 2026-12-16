# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that Snake's Pause button pauses games and does not start them."""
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
    tab = SnakeGame(tk_root, _app())
    yield tab
    tab.on_close()


def test_pause_on_the_start_screen_does_nothing(game):
    game._toggle_pause()
    assert not game._running
    assert game._timer_id is None
    assert game.canvas.find_withtag("overlay")


def test_pause_after_reset_does_nothing(game):
    game._start_game()
    game._reset_game()
    game._toggle_pause()
    assert not game._running


def test_pause_and_resume_a_game(game):
    game._start_game()
    game._toggle_pause()
    assert not game._running
    game._toggle_pause()
    assert game._running
    assert game._food is not None
