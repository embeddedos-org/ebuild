# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that eConverter writes each converted file next to its own source.

The PDF conversions show the path they wrote in the Output File field. The
next conversion took that for the user's choice, so converting a second file
overwrote the first one's PDF.

econverter.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed).
"""

import importlib.util
import os
import pathlib
import re
import sys
import types
from unittest import mock

import pytest

_ECONVERTER = os.path.join(
    os.path.dirname(__file__), "..", "gui", "apps", "econverter.py"
)
AUTO = "Auto (same folder)"


class _Frame:
    def __init__(self, *args, **kwargs):
        pass


class _Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


@pytest.fixture
def conv():
    tkinter = types.ModuleType("tkinter")
    tkinter.END = "end"
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    filedialog = types.ModuleType("tkinter.filedialog")
    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.showerror = mock.Mock()
    tkinter.ttk, tkinter.filedialog, tkinter.messagebox = ttk, filedialog, messagebox
    stubs = {
        "tkinter": tkinter,
        "tkinter.ttk": ttk,
        "tkinter.filedialog": filedialog,
        "tkinter.messagebox": messagebox,
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            "econverter_output_path", _ECONVERTER
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    conv = module.EConverter.__new__(module.EConverter)
    conv.app = mock.Mock()
    conv.preview = mock.Mock()
    conv.src_var = _Var()
    conv.out_var = _Var(AUTO)
    conv.conv_var = _Var()
    conv.dialogs = filedialog
    conv.showerror = messagebox.showerror
    yield conv
    messagebox.showerror.assert_not_called()


def _convert(conv, method, source):
    """Browse for a source file, pick the conversion, press Convert Now."""
    label = next(c[0] for c in conv.CONVERSIONS if c[1] == method)
    conv.conv_var.set(label)
    conv.dialogs.askopenfilename = lambda **kwargs: str(source)
    conv._browse()
    conv._convert()


def _source(folder, name, text):
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def _lines(pdf):
    """The lines of text drawn in one of eConverter's PDFs."""
    return re.findall(rb"\((.*)\) Tj", pdf.read_bytes())


def test_second_file_does_not_overwrite_the_first_pdf(conv, tmp_path):
    first = _source(tmp_path, "first.txt", "FIRST")
    second = _source(tmp_path, "second.txt", "SECOND")
    _convert(conv, "_txt_to_pdf", first)
    _convert(conv, "_txt_to_pdf", second)
    assert _lines(tmp_path / "first.pdf") == [b"FIRST"]
    assert _lines(tmp_path / "second.pdf") == [b"SECOND"]


def test_each_pdf_goes_next_to_its_source(conv, tmp_path):
    folders = [tmp_path / name for name in ("a", "b", "c")]
    for folder in folders:
        folder.mkdir()
        _convert(conv, "_html_to_pdf", _source(folder, "page.html", "<p>x</p>"))
        shown = pathlib.Path(conv.out_var.get()).relative_to(tmp_path)
        assert shown == pathlib.Path(folder.name, "page.pdf")
    assert all((folder / "page.pdf").exists() for folder in folders)


def test_converting_the_same_file_again_replaces_its_pdf(conv, tmp_path):
    source = _source(tmp_path, "note.txt", "OLD")
    _convert(conv, "_txt_to_pdf", source)
    source.write_text("NEW", encoding="utf-8")
    _convert(conv, "_txt_to_pdf", source)
    assert _lines(tmp_path / "note.pdf") == [b"NEW"]


def test_chosen_output_file_is_still_used(conv, tmp_path):
    chosen = tmp_path / "chosen.pdf"
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "one.txt", "ONE"))
    conv.dialogs.asksaveasfilename = lambda **kwargs: str(chosen)
    conv._browse_output()
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "two.txt", "TWO"))
    assert _lines(chosen) == [b"TWO"]
    assert not (tmp_path / "two.pdf").exists()


def test_choosing_the_last_automatic_path_is_respected(conv, tmp_path):
    first = tmp_path / "first.pdf"
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "first.txt", "FIRST"))
    conv.dialogs.asksaveasfilename = lambda **kwargs: str(first)
    conv._browse_output()
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "second.txt", "SECOND"))
    assert _lines(first) == [b"SECOND"]
    assert not (tmp_path / "second.pdf").exists()


def test_failed_conversion_in_between_keeps_the_first_pdf(conv, tmp_path):
    broken = tmp_path / "broken.txt"
    broken.write_bytes(b"\xff\xfe not UTF-8")
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "first.txt", "FIRST"))
    _convert(conv, "_txt_to_pdf", broken)
    conv.showerror.assert_called_once()
    conv.showerror.reset_mock()
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "third.txt", "THIRD"))
    assert _lines(tmp_path / "first.pdf") == [b"FIRST"]
    assert _lines(tmp_path / "third.pdf") == [b"THIRD"]


def test_failed_conversion_keeps_the_chosen_output_file(conv, tmp_path):
    chosen = tmp_path / "chosen.pdf"
    broken = tmp_path / "broken.txt"
    broken.write_bytes(b"\xff\xfe not UTF-8")
    conv.dialogs.asksaveasfilename = lambda **kwargs: str(chosen)
    conv._browse_output()
    _convert(conv, "_txt_to_pdf", broken)
    conv.showerror.assert_called_once()
    conv.showerror.reset_mock()
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "next.txt", "NEXT"))
    assert _lines(chosen) == [b"NEXT"]


def test_typing_an_earlier_automatic_path_is_respected(conv, tmp_path):
    first = tmp_path / "first.pdf"
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "first.txt", "FIRST"))
    conv.out_var.set(str(tmp_path / "typed.pdf"))
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "second.txt", "SECOND"))
    conv.out_var.set(str(first))
    _convert(conv, "_txt_to_pdf", _source(tmp_path, "third.txt", "THIRD"))
    assert _lines(first) == [b"THIRD"]
    assert not (tmp_path / "third.pdf").exists()
