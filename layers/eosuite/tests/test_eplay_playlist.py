# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that ePlay plays the playlist entry the user picks.

The playlist shows file names only. Double-clicking an entry used to change
the title and nothing else, so Play still opened the first file of the last
batch opened.

eplay.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). The stand-in keeps the
playlist's entries and selection, and the system player launch is recorded
instead of run.
"""

import importlib.util
import os
import sys
import types
from pathlib import Path
from unittest import mock

import pytest

_EPLAY = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "eplay.py")


class _Widget:
    """Accepts any widget call; keeps what config() sets."""

    def __init__(self, *args, **kwargs):
        self.options = dict(kwargs)

    def config(self, **kwargs):
        self.options.update(kwargs)

    def __setitem__(self, key, value):
        self.options[key] = value

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Progressbar(_Widget):
    running = False

    def start(self, *args):
        self.running = True

    def stop(self):
        self.running = False


class _Listbox(_Widget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.items = []
        self.selected = []

    def insert(self, index, item):
        if index == "end":
            self.items.append(item)
        else:
            self.items.insert(index, item)

    def size(self):
        return len(self.items)

    def get(self, index):
        return self.items[index]

    def curselection(self):
        return tuple(self.selected)

    def selection_clear(self, first, last=None):
        self.selected = []

    def selection_set(self, index):
        self.selected = [index]


class _IntVar:
    def __init__(self, value=0):
        self.value = value

    def get(self):
        return self.value


def _load_eplay():
    tk = types.ModuleType("tkinter")
    for const in ("X", "W", "LEFT", "END", "CENTER", "FLAT", "HORIZONTAL"):
        setattr(tk, const, const.lower())
    tk.Canvas = _Widget
    tk.Button = _Widget
    tk.Listbox = _Listbox
    tk.IntVar = _IntVar
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Widget
    ttk.Label = _Widget
    ttk.Button = _Widget
    ttk.Scale = _Widget
    ttk.Progressbar = _Progressbar
    filedialog = types.ModuleType("tkinter.filedialog")
    filedialog.askopenfilenames = lambda **kwargs: ()
    tk.ttk = ttk
    tk.filedialog = filedialog
    modules = {"tkinter": tk, "tkinter.ttk": ttk, "tkinter.filedialog": filedialog}
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("eplay_under_test", _EPLAY)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_MODULE = _load_eplay()
_APP = types.SimpleNamespace(
    theme=types.SimpleNamespace(colors={"toolbar_bg": "#2d2d2d", "fg": "#d4d4d4"}),
    set_status=lambda text: None,
)

A = str(Path("music") / "a.mp3")
B = str(Path("music") / "b.ogg")
C = str(Path("music") / "c.flac")


@pytest.fixture
def player():
    return _MODULE.EPlay(None, _APP)


def _open(player, *paths):
    with mock.patch.object(_MODULE.filedialog, "askopenfilenames", return_value=paths):
        player._open_file()


def _pick(player, index):
    """Double-click a playlist entry."""
    player.playlist.selection_set(index)
    player._play_selected()


def _press_play(player):
    """Press Play and return the files handed to the system player."""
    with mock.patch.object(_MODULE.sys, "platform", "linux"):
        with mock.patch.object(_MODULE.subprocess, "Popen") as popen:
            player._play_pause()
    return [call.args[0][1] for call in popen.call_args_list]


def test_play_opens_the_picked_entry(player):
    _open(player, A, B, C)
    _pick(player, 2)
    assert _press_play(player) == [C]
    assert player.file_label.options["text"] == C
    assert player.title_label.options["text"] == "c.flac"


def test_each_pick_plays_its_own_file(player):
    _open(player, A, B, C)
    for index, path in [(1, B), (0, A), (2, C)]:
        _pick(player, index)
        assert _press_play(player) == [path]
        player._stop()


def test_entries_from_an_earlier_open_keep_their_file(player):
    _open(player, A)
    _open(player, B, C)
    assert player.playlist.items == ["a.mp3", "b.ogg", "c.flac"]
    _pick(player, 0)
    assert _press_play(player) == [A]


def test_same_name_in_two_folders(player):
    first = str(Path("one") / "song.mp3")
    second = str(Path("two") / "song.mp3")
    _open(player, first, second)
    _pick(player, 1)
    assert _press_play(player) == [second]


def test_picking_another_file_while_playing_plays_it(player):
    _open(player, A, B)
    assert _press_play(player) == [A]
    _pick(player, 1)
    assert player.progress.running is False
    assert _press_play(player) == [B]
    assert player._playing is True


def test_picking_the_playing_file_keeps_play_as_pause(player):
    _open(player, A, B)
    assert _press_play(player) == [A]
    _pick(player, 0)
    assert _press_play(player) == []  # pauses, as before
    assert player._playing is False


def test_open_then_play_without_picking(player):
    _open(player, A, B)
    assert _press_play(player) == [A]
