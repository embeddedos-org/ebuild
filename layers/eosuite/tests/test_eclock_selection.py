# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eClock's one-second refresh keeps the selected row."""
import types

import pytest

from gui.apps.eclock import DEFAULT_CITIES, EClock
from gui.styles import DARK

pytestmark = pytest.mark.gui


def _app(**extra):
    return types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=lambda text: None,
        **extra,
    )


@pytest.fixture
def clock(tk_root):
    tab = EClock(tk_root, _app())
    tab.on_close()  # the tests call the refresh themselves
    return tab


def _cities(clock):
    return [clock.tree.item(row, "values")[0] for row in clock.tree.get_children()]


def _select(clock, city):
    row = clock.tree.get_children()[_cities(clock).index(city)]
    clock.tree.selection_set((row,))


def test_selected_city_can_be_removed_after_a_refresh(clock):
    _select(clock, "Tokyo")
    clock._update_times()
    clock._remove_city()
    assert "Tokyo" not in _cities(clock)
    assert "Tokyo" not in clock._cities


def test_refresh_updates_the_time_without_new_rows(clock):
    rows = clock.tree.get_children()
    clock.tree.set(rows[0], "Time", "old")
    clock._update_times()
    assert clock.tree.get_children() == rows
    assert clock.tree.set(rows[0], "Time") != "old"


def test_add_and_remove_keep_the_order(clock):
    clock.add_var.set("Paris")
    clock._add_city()
    _select(clock, "London")
    clock._remove_city()
    expected = [c for c in DEFAULT_CITIES if c != "London"] + ["Paris"]
    assert _cities(clock) == expected
