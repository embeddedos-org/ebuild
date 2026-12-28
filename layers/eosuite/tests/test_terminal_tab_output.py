# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for the text TerminalTab shows: UTF-8 characters and ANSI colours.

The tab is built without a window: _read_output() and _append_text() run on a
bare instance with a small text recorder in place of the Tk widget. The module
is loaded against a tkinter stand-in, so no display is needed.
"""
import importlib.util
import io
import sys
import types
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "gui" / "terminal_tab.py"


class _Frame:
    pass


@pytest.fixture
def terminal_tab(monkeypatch):
    tk = types.ModuleType("tkinter")
    tk.END, tk.NORMAL = "end", "normal"
    tk.ttk = types.ModuleType("tkinter.ttk")
    tk.ttk.Frame = _Frame
    tk.scrolledtext = types.ModuleType("tkinter.scrolledtext")
    for module in (tk, tk.ttk, tk.scrolledtext):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    spec = importlib.util.spec_from_file_location("terminal_tab_under_test", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TerminalTab


class _Output:
    """Records inserted text with the tags it was given."""

    def __init__(self):
        self.runs = []

    def insert(self, _index, text, tags=()):
        self.runs.append((text, tuple(tags)))

    def config(self, **_kw):
        pass

    def tag_add(self, *_args):
        pass

    def see(self, _index):
        pass

    @property
    def text(self):
        return "".join(text for text, _tags in self.runs)

    def tags_of(self, text):
        return [tags for run, tags in self.runs if run == text]


class _Pipe(io.RawIOBase):
    """Unbuffered pipe that hands out the given pieces, one per read at most."""

    def __init__(self, pieces):
        self._pieces = list(pieces)

    def readable(self):
        return True

    def readinto(self, buffer):
        if not self._pieces:
            return 0
        piece = self._pieces.pop(0)
        count = min(len(buffer), len(piece))
        buffer[:count] = piece[:count]
        if count < len(piece):
            self._pieces.insert(0, piece[count:])
        return count

    @property
    def exhausted(self):
        return not self._pieces


class _Process:
    def __init__(self, pieces):
        self.stdout = _Pipe(pieces)

    def poll(self):
        return 0 if self.stdout.exhausted else None

    def wait(self):
        return 0


def _run(tab_class, *pieces):
    tab = tab_class.__new__(tab_class)
    tab.output = _Output()
    tab.process = _Process(pieces)
    tab._running = True
    tab._ansi_partial, tab._ansi_color, tab._ansi_bold = "", None, False
    tab.after = lambda _ms, func, *args: func(*args)
    tab._read_output()
    return tab.output


EXITED = "\n[Process exited]\n"


def test_plain_ascii(terminal_tab):
    assert _run(terminal_tab, b"hello\n").text == "hello\n" + EXITED


def test_non_ascii_text_is_readable(terminal_tab):
    text = "café – 温度 21 °C ✓\n"
    assert _run(terminal_tab, text.encode("utf-8")).text == text + EXITED


def test_character_split_between_two_reads(terminal_tab):
    raw = "✓ done".encode("utf-8")
    assert _run(terminal_tab, raw[:1], raw[1:2], raw[2:]).text == "✓ done" + EXITED


def test_invalid_bytes_are_replaced_not_lost(terminal_tab):
    assert _run(terminal_tab, b"a\xffb").text == "a\ufffdb" + EXITED
    assert _run(terminal_tab, b"a\xe2\x9c").text == "a\ufffd" + EXITED


def test_colour_codes_are_applied_not_printed(terminal_tab):
    out = _run(terminal_tab, b"ok \x1b[31merror\x1b[0m end")
    assert out.text == "ok error end" + EXITED
    assert out.tags_of("ok ") == [()]
    assert out.tags_of("error") == [("ansi_31",)]
    assert out.tags_of(" end") == [()]


def test_grep_style_colour_and_erase_codes(terminal_tab):
    out = _run(terminal_tab, b"\x1b[01;32m\x1b[Kmatch\x1b[m\x1b[K rest")
    assert out.text == "match rest" + EXITED
    assert out.tags_of("match") == [("ansi_32", "bold")]
    assert out.tags_of(" rest") == [()]


def test_colour_code_split_between_reads(terminal_tab):
    raw = b"\x1b[31mred\x1b[0m"
    for cut in range(1, len(raw)):
        out = _run(terminal_tab, raw[:cut], raw[cut:])
        assert out.text == "red" + EXITED, cut
        assert {tags for text, tags in out.runs if text in "red"} == {("ansi_31",)}, cut


def test_colour_lasts_until_it_is_reset(terminal_tab):
    out = _run(terminal_tab, b"\x1b[33mone\n", b"two\n", b"\x1b[39mthree")
    assert out.tags_of("one\n") == [("ansi_33",)]
    assert out.tags_of("two\n") == [("ansi_33",)]
    assert out.tags_of("three") == [()]


def test_256_colour_values_are_not_read_as_codes(terminal_tab):
    out = _run(terminal_tab, b"\x1b[38;5;34mtext\x1b[0m")
    assert out.text == "text" + EXITED
    assert out.tags_of("text") == [()]
