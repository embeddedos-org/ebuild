# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that a closed eTimer tab stops refreshing itself."""
import pytest

from gui.apps.etimer import ETimer

pytestmark = pytest.mark.gui


@pytest.fixture
def timer(tk_root):
    """An ETimer whose after() callbacks are run by the test."""
    tab = ETimer(tk_root, None)
    tab.pending = []
    tab.bells = []
    tab.after = lambda ms, func: tab.pending.append(func)
    tab.bell = lambda: tab.bells.append(1)
    return tab


def _run_pending(timer):
    due, timer.pending = timer.pending, []
    for func in due:
        func()


def _close(timer):
    """What MainWindow does before it takes a tab out of the notebook."""
    if hasattr(timer, "on_close"):
        timer.on_close()


def test_closed_stopwatch_stops(timer):
    timer._sw_start_cmd()
    _run_pending(timer)
    assert len(timer.pending) == 1
    _close(timer)
    _run_pending(timer)
    assert timer.pending == []


def test_closed_countdown_stops_without_ringing(timer):
    timer.cd_min.set("0")
    timer.cd_sec.set("5")
    timer._cd_start()
    _close(timer)
    for _ in range(10):
        _run_pending(timer)
    assert timer.pending == []
    assert timer.bells == []


def test_closing_an_idle_timer_is_harmless(timer):
    _close(timer)
    assert timer.pending == []
