# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eCal reacts to the keyboard only while it is in front."""
import types
from tkinter import ttk

import pytest

from gui.apps.ecal import ECal
from gui.styles import DARK

pytestmark = pytest.mark.gui


def _app(**extra):
    return types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=lambda text: None,
        **extra,
    )


def _key(widget, char, keysym=None):
    return types.SimpleNamespace(widget=widget, char=char, keysym=keysym or char)


def _entry(tk_root, visible):
    widget = ttk.Entry(tk_root)
    widget.winfo_viewable = lambda: int(visible)
    return widget


@pytest.fixture
def cal(tk_root):
    """An eCal tab that believes it is on screen; the test root is hidden."""
    tab = ECal(tk_root, _app())
    tab.visible = True
    tab.winfo_viewable = lambda: int(tab.visible)
    return tab


def test_keys_reach_the_visible_calculator(cal, tk_root):
    for char in "2+3":
        cal._basic_key_handler(_key(tk_root, char))
    cal._basic_key_handler(_key(tk_root, "\r", "Return"))
    assert cal.basic_result.get() == "5"


def test_hidden_calculator_ignores_keys(cal, tk_root):
    cal.basic_expression.set("12+")
    cal.visible = False
    for char, keysym in (("7", "7"), ("\x1b", "Escape"), ("\x08", "BackSpace")):
        cal._basic_key_handler(_key(tk_root, char, keysym))
    assert cal.basic_expression.get() == "12+"


def test_key_typed_in_a_visible_text_field_is_not_taken(cal, tk_root):
    cal._basic_key_handler(_key(_entry(tk_root, visible=True), "7"))
    assert cal.basic_expression.get() == ""


def test_focus_left_in_a_hidden_text_field_does_not_block_typing(cal, tk_root):
    cal._basic_key_handler(_key(_entry(tk_root, visible=False), "7"))
    assert cal.basic_expression.get() == "7"


def test_a_second_calculator_keeps_the_first_one_listening(cal, tk_root):
    before = tk_root.bind_all("<Key>").count("_basic_key_handler")
    ECal(tk_root, _app())
    assert tk_root.bind_all("<Key>").count("_basic_key_handler") > before
