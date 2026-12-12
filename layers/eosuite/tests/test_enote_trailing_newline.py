# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that eNote saves and replaces the text it shows, without the newline
the Tk text widget keeps after it.

A Tk text widget always ends with a newline of its own, and
``get("1.0", END)`` includes it. eNote wrote that to the file on every Save
and Save As, so each open and save added a blank line to the file, and put
it back into the widget on every Replace All, so each replace added one more
blank line to the document.

enote.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). The stand-in's text
widget keeps a final newline after its content, as Tk's does.
"""

import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_ENOTE = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "enote.py")


class _Widget:
    """Accepts any widget call and does nothing; keeps its options."""

    def __init__(self, *args, **kwargs):
        self.options = dict(kwargs)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Text(_Widget):
    """Text widget: the content, then the newline Tk always keeps after it."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.content = ""

    def _pos(self, index):
        if index == "1.0":
            return 0
        if index == "end-1c":
            return len(self.content)
        if index == "end":
            return len(self.content) + 1
        raise AssertionError(f"index not modelled: {index!r}")

    def get(self, first, last):
        return (self.content + "\n")[self._pos(first) : self._pos(last)]

    def insert(self, index, text):
        pos = min(self._pos(index), len(self.content))
        self.content = self.content[:pos] + text + self.content[pos:]

    def delete(self, first, last):
        start = self._pos(first)
        end = min(self._pos(last), len(self.content))
        self.content = self.content[:start] + self.content[end:]


class _StringVar:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


_BUTTONS = []
_VARS = []


class _Button(_Widget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _BUTTONS.append(self)


def _string_var(*args, **kwargs):
    var = _StringVar(*args, **kwargs)
    _VARS.append(var)
    return var


def _load_enote():
    tk = types.ModuleType("tkinter")
    for const in (
        "X",
        "LEFT",
        "RIGHT",
        "BOTH",
        "BOTTOM",
        "END",
        "INSERT",
        "WORD",
        "FLAT",
    ):
        setattr(tk, const, const.lower())
    tk.Toplevel = _Widget
    tk.StringVar = _string_var
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Widget
    ttk.Label = _Widget
    ttk.Button = _Button
    ttk.Entry = _Widget
    filedialog = types.ModuleType("tkinter.filedialog")
    filedialog.askopenfilename = lambda **kwargs: ""
    filedialog.asksaveasfilename = lambda **kwargs: ""
    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.showinfo = lambda *args, **kwargs: None
    scrolledtext = types.ModuleType("tkinter.scrolledtext")
    scrolledtext.ScrolledText = _Text
    tk.ttk = ttk
    tk.filedialog = filedialog
    tk.messagebox = messagebox
    tk.scrolledtext = scrolledtext
    modules = {
        "tkinter": tk,
        "tkinter.ttk": ttk,
        "tkinter.filedialog": filedialog,
        "tkinter.messagebox": messagebox,
        "tkinter.scrolledtext": scrolledtext,
    }
    with mock.patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location("enote_under_test", _ENOTE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


_MODULE = _load_enote()
_APP = types.SimpleNamespace(
    theme=types.SimpleNamespace(colors={"input_bg": "#3c3c3c", "input_fg": "#d4d4d4"}),
    set_status=lambda text: None,
)


@pytest.fixture
def note():
    return _MODULE.ENote(None, _APP)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _open(note, path):
    with mock.patch.object(_MODULE.filedialog, "askopenfilename", return_value=path):
        note._open()


def _replace_all(note, find, replace):
    """Open Find & Replace, fill in both fields and press Replace All."""
    _BUTTONS.clear()
    _VARS.clear()
    note._replace()
    find_var, repl_var = _VARS
    find_var.set(find)
    repl_var.set(replace)
    (button,) = [b for b in _BUTTONS if b.options.get("text") == "Replace All"]
    button.options["command"]()


def test_widget_stand_in_keeps_a_final_newline():
    text = _Text()
    text.insert("1.0", "abc")
    assert text.get("1.0", "end") == "abc\n"
    assert text.get("1.0", "end-1c") == "abc"


@pytest.mark.parametrize(
    "original", ["line one\nline two", "line one\nline two\n", "", "x"]
)
def test_open_and_save_leaves_the_file_unchanged(note, tmp_path, original):
    path = str(tmp_path / "notes.txt")
    _write(path, original)
    for _ in range(3):
        _open(note, path)
        note._save()
        assert _read(path) == original


def test_save_as_writes_what_was_typed(note, tmp_path):
    path = str(tmp_path / "typed.txt")
    note.text.insert("1.0", "Hello File!")
    with mock.patch.object(_MODULE.filedialog, "asksaveasfilename", return_value=path):
        note._save_as()
    assert _read(path) == "Hello File!"
    assert note._filepath == path


def test_replace_all_adds_no_blank_lines(note):
    note.text.insert("1.0", "a cat and a cat")
    _replace_all(note, "cat", "dog")
    assert note.text.get("1.0", "end-1c") == "a dog and a dog"
    for _ in range(3):
        _replace_all(note, "dog", "dog")
    assert note.text.get("1.0", "end-1c") == "a dog and a dog"


def test_replace_then_save(note, tmp_path):
    path = str(tmp_path / "pets.txt")
    _write(path, "cat\ncat\n")
    _open(note, path)
    _replace_all(note, "cat", "dog")
    note._save()
    assert _read(path) == "dog\ndog\n"
