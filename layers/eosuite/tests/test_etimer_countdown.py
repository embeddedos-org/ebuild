# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for the eTimer countdown's Pause and Reset buttons.

etimer.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). The stand-in records
the callbacks scheduled with ``after()`` and the bells rung, so a test can
fire the countdown's one-second ticks by hand.
"""

import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_ETIMER = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "etimer.py")


class _Widget:
    """Accepts any widget call; remembers the options it was configured with."""

    def __init__(self, *args, **kwargs):
        self.options = dict(kwargs)

    def config(self, **kwargs):
        self.options.update(kwargs)

    configure = config

    def __setitem__(self, key, value):
        self.options[key] = value

    def __getitem__(self, key):
        return self.options.get(key)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Frame(_Widget):
    """Base frame that records after() callbacks and bells."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pending = {}
        self.bells = 0
        self._next_id = 0

    def after(self, ms, func):
        self._next_id += 1
        after_id = f"after#{self._next_id}"
        self.pending[after_id] = func
        return after_id

    def after_cancel(self, after_id):
        self.pending.pop(after_id, None)

    def bell(self):
        self.bells += 1

    def run_pending(self):
        """Fire every callback scheduled so far: one second of Tk's event loop."""
        due, self.pending = self.pending, {}
        for func in due.values():
            func()


class _StringVar:
    def __init__(self, value=""):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


def _load_etimer():
    tk = types.ModuleType("tkinter")
    for const in ("X", "Y", "BOTH", "LEFT", "RIGHT", "CENTER", "END"):
        setattr(tk, const, const.lower())
    tk.Listbox = _Widget
    tk.StringVar = _StringVar
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    for name in ("Notebook", "Label", "Button", "Entry", "Progressbar"):
        setattr(ttk, name, _Widget)
    tk.ttk = ttk
    with mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.ttk": ttk}):
        spec = importlib.util.spec_from_file_location("etimer_under_test", _ETIMER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


@pytest.fixture
def timer():
    t = _load_etimer().ETimer(None, None)
    t.cd_min.set("0")
    t.cd_sec.set("10")
    return t


def _display(t):
    return t.cd_display.options["text"]


def test_countdown_runs_to_zero_and_rings_once(timer):
    timer._cd_start()
    assert _display(timer) == "00:09"
    for _ in range(9):
        timer.run_pending()
    assert _display(timer) == "00:00"
    timer.run_pending()
    assert timer.bells == 1
    assert timer.pending == {}


def test_pause_leaves_nothing_scheduled(timer):
    timer._cd_start()
    timer._cd_pause()
    assert timer.pending == {}, "a paused countdown must not keep a tick scheduled"


def test_reset_while_running_stays_reset(timer):
    timer._cd_start()
    timer.run_pending()
    timer._cd_reset()
    shown = _display(timer)
    assert timer.pending == {}, "a reset countdown must not keep a tick scheduled"
    timer.run_pending()
    assert _display(timer) == shown
    assert timer.cd_progress["value"] == 0
    assert timer.bells == 0


def test_quick_pause_and_start_count_one_second_per_second(timer):
    timer._cd_start()  # 10 -> 9
    for _ in range(3):  # pause and start again before the next tick
        timer._cd_pause()
        timer._cd_start()  # each start ticks once at once, as before
    assert timer._cd_remaining == 6
    assert len(timer.pending) == 1
    timer.run_pending()
    assert timer._cd_remaining == 5
    assert len(timer.pending) == 1


def test_reset_and_start_again_runs_one_countdown(timer):
    timer._cd_start()
    timer._cd_reset()
    timer._cd_start()
    assert timer._cd_remaining == 9
    timer.run_pending()
    assert timer._cd_remaining == 8
    assert len(timer.pending) == 1
