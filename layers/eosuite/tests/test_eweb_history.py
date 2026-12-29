# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for eWeb's Back, Forward and Refresh history.

eweb.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). Page loads go through
the real _navigate -> _fetch_and_render -> _render_page path; only the
network call, the worker thread and Tk's after() are replaced, so each
load finishes before the next step of the test.
"""
import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_EWEB = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "eweb.py")


class _Widget:
    """Accepts any widget call and does nothing."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Frame(_Widget):
    """Base frame whose after() runs the callback at once."""

    def after(self, ms, func=None, *args):
        if func is not None:
            func(*args)
        return "after#1"


class _StringVar:
    def __init__(self, value=""):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class _Thread:
    """Runs its target when started, so a page load is finished on return."""

    def __init__(self, target=None, args=(), daemon=None):
        self._target = target
        self._args = args

    def start(self):
        self._target(*self._args)


class _Response:
    def __init__(self, url):
        self._body = f"<html><head><title>{url}</title></head><body>{url}</body></html>"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body.encode("utf-8")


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
    for name in ("Button", "Entry", "Label", "Scrollbar"):
        setattr(ttk, name, _Widget)
    ttk.Frame = _Frame
    tk.ttk = ttk
    scrolledtext = types.ModuleType("tkinter.scrolledtext")
    scrolledtext.ScrolledText = _Widget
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


@pytest.fixture
def browser():
    module = _load_eweb()
    app = types.SimpleNamespace(
        theme=types.SimpleNamespace(colors={"input_bg": "#000", "input_fg": "#fff",
                                            "bg": "#1e1e1e"}, is_dark=True))
    b = module.EWeb(None, app)
    b.fetched = []

    def urlopen(req, timeout=None):
        b.fetched.append(req.full_url)
        return _Response(req.full_url)

    with mock.patch.object(module, "threading", types.SimpleNamespace(Thread=_Thread)), \
            mock.patch.object(module.urllib.request, "urlopen", urlopen):
        yield b


A, B, C, D = (f"https://example.com/{p}" for p in "abcd")


def _visit(b, url):
    b.url_var.set(url)
    b._navigate()


def test_back_then_forward_returns_to_the_later_page(browser):
    for url in (A, B, C):
        _visit(browser, url)
    browser._go_back()
    assert browser.url_var.get() == B
    browser._go_forward()
    assert browser.url_var.get() == C
    assert browser.fetched[-1] == C
    assert browser._history == [A, B, C]
    assert browser._history_idx == 2


def test_back_twice_then_forward_twice(browser):
    for url in (A, B, C):
        _visit(browser, url)
    browser._go_back()
    browser._go_back()
    assert browser.url_var.get() == A
    assert browser._history_idx == 0
    browser._go_forward()
    browser._go_forward()
    assert browser.url_var.get() == C
    assert browser._history == [A, B, C]
    assert browser._history_idx == 2


def test_new_page_after_back_drops_the_forward_pages(browser):
    for url in (A, B, C):
        _visit(browser, url)
    browser._go_back()
    _visit(browser, D)
    assert browser._history == [A, B, D]
    assert browser._history_idx == 2
    browser._go_forward()  # nothing ahead: stays on D
    assert browser.url_var.get() == D


def test_refresh_does_not_add_a_history_entry(browser):
    _visit(browser, A)
    _visit(browser, B)
    browser._refresh()
    assert browser.fetched == [A, B, B]
    assert browser._history == [A, B]
    browser._go_back()
    assert browser.url_var.get() == A
