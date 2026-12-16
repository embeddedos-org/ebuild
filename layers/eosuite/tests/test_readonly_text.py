# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that the apps can write to their read-only text areas."""
import types

import pytest

from gui.apps.chess import Chess
from gui.apps.dice import DiceRoller
from gui.apps.ebuffer import EBuffer
from gui.apps.echat import EChat
from gui.apps.ecleaner import ECleaner
from gui.apps.epdf import EPdf
from gui.apps.etunnel import ETunnel
from gui.apps.eviewer import EViewer
from gui.apps.eweb import EWeb, RichHTMLParser
from gui.styles import DARK

pytestmark = pytest.mark.gui


def _app(**extra):
    return types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=lambda text: None,
        **extra,
    )


def _page(text):
    parser = RichHTMLParser()
    parser.feed(f"<p>{text}</p>")
    return parser


def _set(app, **attributes):
    for name, value in attributes.items():
        setattr(app, name, value)


CASES = [
    (Chess, "history_text", lambda a: a._make_move(6, 4, 4, 4), "1. "),
    (Chess, "history_text", lambda a: (a._make_move(6, 4, 4, 4), a._new_game()), ""),
    (DiceRoller, "history_text", lambda a: a._roll(), "Roll #1: 2d6"),
    (DiceRoller, "history_text", lambda a: (a._roll(), a._clear()), ""),
    (EBuffer, "preview_text", lambda a: a._preview_slot("slot"), "slot"),
    (EChat, "chat_display", lambda a: a._add_message("Ada", "hello"), "Ada: hello"),
    (EChat, "chat_display", lambda a: a._add_system_message("note"), "note"),
    (EChat, "chat_display", lambda a: a._clear(), "Chat cleared."),
    (ETunnel, "log_text", lambda a: a._log("started"), "started"),
    (EViewer, "hex_view", lambda a: (_set(a, _data=b"AB"), a._render()), "41 42"),
    (EWeb, "content", lambda a: a._render_page("https://x", _page("page")), "page"),
    (EWeb, "content", lambda a: a._render_error("https://x", "refused"), "refused"),
    (EPdf, "text_view", lambda a: (_set(a, _pages=["one"], _current_page=0), a._show_page()), "one"),
]


@pytest.mark.parametrize(
    "app_class, widget, write, expected", CASES,
    ids=[f"{case[0].__name__}-{i}" for i, case in enumerate(CASES)],
)
def test_text_is_written_and_stays_read_only(tk_root, app_class, widget, write, expected):
    app = app_class(tk_root, _app())
    if hasattr(app, "on_close"):
        app.on_close()  # stops eBuffer's timer
    write(app)
    text = getattr(app, widget)
    assert str(text["state"]) == "disabled"
    content = text.get("1.0", "end-1c")
    assert expected in content if expected else content == ""


def test_ecleaner_log(tk_root):
    cleaner = ECleaner(tk_root, _app())
    cleaner._log("a line")
    assert "a line" in cleaner.results_text.get("1.0", "end")
    assert str(cleaner.results_text["state"]) == "disabled"
