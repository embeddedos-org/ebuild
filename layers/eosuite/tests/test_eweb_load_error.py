# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for the message eWeb shows when a page fails to load.

eweb.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). Loads go through the
real _navigate -> _fetch_and_render path with the network call failing.
As in Tk, a callback passed to after() runs later, from the event loop,
not inside the code that scheduled it; run_pending() plays that part.
"""
import importlib.util
import os
import sys
import types
import urllib.error
from unittest import mock

import pytest

_EWEB = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "eweb.py")

_pending = []


def run_pending():
    """Run the callbacks scheduled with after(), as Tk's event loop would."""
    while _pending:
        func, args = _pending.pop(0)
        func(*args)


class _Widget:
    """Accepts any widget call; records shown text and inserted text."""

    def __init__(self, *args, **kwargs):
        self.texts = [kwargs["text"]] if "text" in kwargs else []
        self.inserted = []

    def config(self, **kwargs):
        if "text" in kwargs:
            self.texts.append(kwargs["text"])

    configure = config

    def insert(self, index, text, *tags):
        self.inserted.append(text)

    def after(self, ms, func=None, *args):
        if func is not None:
            _pending.append((func, args))
        return "after#1"

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Label(_Widget):
    created = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _Label.created.append(self)


class _StringVar:
    def __init__(self, value=""):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class _Thread:
    """Runs its target when started, so the load has finished on return."""

    def __init__(self, target=None, args=(), daemon=None):
        self._target = target
        self._args = args

    def start(self):
        self._target(*self._args)


def _load_eweb():
    tk = types.ModuleType("tkinter")
    for const in ("X", "Y", "LEFT", "RIGHT", "BOTH", "WORD", "DISABLED",
                  "NORMAL", "FLAT", "BOTTOM", "END"):
        setattr(tk, const, const.lower())
    tk.StringVar = _StringVar
    tk.Text = _Widget
    tk.Menu = _Widget
    tk.Toplevel = _Widget
    ttk = types.ModuleType("tkinter.ttk")
    for name in ("Button", "Entry", "Scrollbar", "Frame"):
        setattr(ttk, name, _Widget)
    ttk.Label = _Label
    tk.ttk = ttk
    scrolledtext = types.ModuleType("tkinter.scrolledtext")
    messagebox = types.ModuleType("tkinter.messagebox")
    tk.scrolledtext = scrolledtext
    tk.messagebox = messagebox
    modules = {"tkinter": tk, "tkinter.ttk": ttk,
               "tkinter.scrolledtext": scrolledtext,
               "tkinter.messagebox": messagebox}
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("eweb_under_test", _EWEB)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def _refuse(req, timeout=None):
    raise urllib.error.URLError("connection refused")


@pytest.fixture
def browser():
    _pending.clear()
    _Label.created.clear()
    module = _load_eweb()
    app = types.SimpleNamespace(
        theme=types.SimpleNamespace(colors={"input_bg": "#000", "input_fg": "#fff",
                                            "bg": "#1e1e1e"}, is_dark=True))
    b = module.EWeb(None, app)
    with mock.patch.object(module, "threading", types.SimpleNamespace(Thread=_Thread)), \
            mock.patch.object(module.urllib.request, "urlopen", _refuse):
        yield b


def test_failed_load_shows_the_error_page(browser):
    browser.url_var.set("https://unreachable.example/")
    browser._navigate()
    run_pending()
    page = "".join(browser.content.inserted)
    assert "Error loading page" in page
    assert "connection refused" in page
    assert browser.status_label.texts[-1].startswith("Error: ")


def test_failed_load_in_a_popup_shows_the_error(browser):
    browser._open_url_popup("https://unreachable.example/")
    run_pending()
    popup_status = _Label.created[-1]
    assert popup_status.texts[-1].startswith("Error: ")
    assert "connection refused" in popup_status.texts[-1]
