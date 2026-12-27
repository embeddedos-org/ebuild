# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that eNote keeps the open document when another file cannot be opened.

Open cleared the editor before it read the new file. For a file that is not
UTF-8 text the read raised, so the document on screen was gone, while Save
still pointed at its file and would have written the empty editor over it.

enote.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed).
"""

import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_ENOTE = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "enote.py")


class _Frame:
    def __init__(self, *args, **kwargs):
        pass


class _Text:
    """Text widget holding a string; only whole-document calls are needed."""

    def __init__(self, content=""):
        self.content = content

    def get(self, first, last):
        assert (first, last) == ("1.0", "end-1c")
        return self.content

    def insert(self, index, text):
        assert index == "1.0"
        self.content = text + self.content

    def delete(self, first, last):
        assert (first, last) == ("1.0", "end")
        self.content = ""


@pytest.fixture
def note(tmp_path):
    """eNote with my.txt open and one unsaved change in the editor."""
    tkinter = types.ModuleType("tkinter")
    tkinter.END = "end"
    stubs = {"tkinter": tkinter}
    for name in ("ttk", "filedialog", "messagebox", "scrolledtext"):
        module = types.ModuleType(f"tkinter.{name}")
        setattr(tkinter, name, module)
        stubs[f"tkinter.{name}"] = module
    tkinter.ttk.Frame = _Frame
    tkinter.messagebox.showerror = mock.Mock()
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("enote_open_error", _ENOTE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    mine = tmp_path / "my.txt"
    mine.write_text("saved", encoding="utf-8")
    note = module.ENote.__new__(module.ENote)
    note.text = _Text("saved and edited")
    note.file_label = mock.Mock()
    note._filepath = str(mine)
    note.dialogs = tkinter.filedialog
    note.showerror = tkinter.messagebox.showerror
    return note


def _open(note, path):
    note.dialogs.askopenfilename = lambda **kwargs: str(path)
    try:
        note._open()
    except (OSError, UnicodeDecodeError):
        pass  # Tk prints an exception raised in a button command and goes on


def _latin1(folder):
    path = folder / "latin1.txt"
    path.write_bytes("caf\u00e9".encode("latin-1"))
    return path


def test_document_survives_a_file_that_is_not_utf8(note, tmp_path):
    _open(note, _latin1(tmp_path))
    assert note.text.content == "saved and edited"


def test_save_after_a_failed_open_keeps_the_document(note, tmp_path):
    _open(note, _latin1(tmp_path))
    note._save()
    assert (tmp_path / "my.txt").read_text(encoding="utf-8") == "saved and edited"


def test_failed_open_is_reported(note, tmp_path):
    _open(note, _latin1(tmp_path))
    note.showerror.assert_called_once()
    assert "latin1.txt" in note.showerror.call_args.args[1]
    note.file_label.config.assert_not_called()


def test_missing_file_is_reported(note, tmp_path):
    _open(note, tmp_path / "gone.txt")
    note.showerror.assert_called_once()
    assert note.text.content == "saved and edited"


def test_open_replaces_the_document(note, tmp_path):
    other = tmp_path / "other.txt"
    other.write_text("other caf\u00e9\n", encoding="utf-8")
    _open(note, other)
    assert note.text.content == "other caf\u00e9\n"
    assert note._filepath == str(other)
    note.showerror.assert_not_called()
