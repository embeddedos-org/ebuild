# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that closing eBuffer stops its clipboard polling.

The main window closes a tool tab with ``on_close()`` and
``notebook.forget()``, which hides the widget but does not destroy it, so
anything the tab scheduled with ``after()`` keeps running unless
``on_close()`` cancels it.

ebuffer.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). The stand-in records
the callbacks scheduled with ``after()`` and serves a fake clipboard.
"""

import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_EBUFFER = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "ebuffer.py")


class _Clipboard:
    text = ""


class _Widget:
    """Accepts any widget call and does nothing."""

    def __init__(self, *args, **kwargs):
        pass

    def winfo_children(self):
        return []

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Frame(_Widget):
    """Base frame that records after() callbacks and reads the fake clipboard."""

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

    def clipboard_get(self):
        return _Clipboard.text


class _TclError(Exception):
    pass


def _load_ebuffer():
    tk = types.ModuleType("tkinter")
    for const in (
        "X",
        "Y",
        "W",
        "LEFT",
        "RIGHT",
        "BOTH",
        "END",
        "VERTICAL",
        "NORMAL",
        "DISABLED",
        "FLAT",
    ):
        setattr(tk, const, const.lower())
    tk.TclError = _TclError
    tk.Canvas = _Widget
    tk.Text = _Widget
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    ttk.Label = _Widget
    ttk.Button = _Widget
    ttk.Scrollbar = _Widget
    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.askyesno = lambda *args, **kwargs: True
    tk.ttk = ttk
    tk.messagebox = messagebox
    modules = {"tkinter": tk, "tkinter.ttk": ttk, "tkinter.messagebox": messagebox}
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("ebuffer_under_test", _EBUFFER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_MODULE = _load_ebuffer()
_APP = types.SimpleNamespace(
    theme=types.SimpleNamespace(
        colors={"bg": "#1e1e1e", "input_bg": "#3c3c3c", "input_fg": "#d4d4d4"}
    ),
    set_status=lambda text: None,
)


def _close_tab(tab):
    """What MainWindow does when a tool tab is closed (before notebook.forget)."""
    if hasattr(tab, "on_close"):
        tab.on_close()


@pytest.fixture
def buffer():
    _Clipboard.text = "first"
    return _MODULE.EBuffer(None, _APP)


def test_open_buffer_keeps_capturing(buffer):
    assert buffer._slots == ["first"]
    _Clipboard.text = "second"
    buffer.run_pending()
    assert buffer._slots == ["second", "first"]
    assert len(buffer.pending) == 1


def test_close_leaves_no_poll_scheduled(buffer):
    _close_tab(buffer)
    assert buffer.pending == {}


def test_closed_buffer_stops_reading_the_clipboard(buffer):
    _close_tab(buffer)
    for i in range(5):
        _Clipboard.text = f"copied after close {i}"
        buffer.run_pending()
    assert buffer._slots == ["first"]


def test_reopening_does_not_leave_closed_buffers_polling():
    closed = []
    for _ in range(3):
        _Clipboard.text = "x"
        tab = _MODULE.EBuffer(None, _APP)
        _close_tab(tab)
        closed.append(tab)
    assert [len(tab.pending) for tab in closed] == [0, 0, 0]


def test_close_twice_is_harmless(buffer):
    _close_tab(buffer)
    _close_tab(buffer)
    assert buffer.pending == {}
