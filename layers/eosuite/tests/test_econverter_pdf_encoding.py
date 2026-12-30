# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that eConverter's PDFs show non-ASCII text.

The font had no /Encoding and the text was written as UTF-8, so a reader drew
each byte of "é" as a character of its own.

econverter.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed).
"""

import importlib.util
import os
import re
import sys
import types
from unittest import mock

import pytest

_ECONVERTER = os.path.join(
    os.path.dirname(__file__), "..", "gui", "apps", "econverter.py"
)


@pytest.fixture
def conv():
    tkinter = types.ModuleType("tkinter")
    tkinter.ttk = types.ModuleType("tkinter.ttk")
    tkinter.ttk.Frame = object
    tkinter.filedialog = types.ModuleType("tkinter.filedialog")
    tkinter.messagebox = types.ModuleType("tkinter.messagebox")
    stubs = {
        "tkinter": tkinter,
        "tkinter.ttk": tkinter.ttk,
        "tkinter.filedialog": tkinter.filedialog,
        "tkinter.messagebox": tkinter.messagebox,
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            "econverter_pdf_encoding", _ECONVERTER
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    conv = module.EConverter.__new__(module.EConverter)
    conv.out_var = mock.Mock()
    conv._log = mock.Mock()
    return conv


def _shown(pdf):
    """The text a reader shows, one string for each line drawn."""
    data = pdf.read_bytes()
    assert b"/BaseFont /Courier /Encoding /WinAnsiEncoding" in data
    return [
        re.sub(rb"\\(.)", rb"\1", line).decode("cp1252")
        for line in re.findall(rb"\((.*)\) Tj", data)
    ]


@pytest.mark.parametrize("text", [
    "café résumé naïve ñ ß Å",
    "dash — “quoted” ‘single’ … • € ™",
    "plain (ASCII) with \\ backslash and \\351",
    "é1 (é) \\é",
])
def test_text_is_shown_as_written(conv, tmp_path, text):
    out = tmp_path / "out.pdf"
    assert conv._text_to_pdf_file(text, str(out)) == 0
    assert _shown(out) == [text]


def test_accents_are_single_bytes_epdf_can_read(conv, tmp_path):
    # ePDF's built-in reader decodes the bytes as Latin-1, without unescaping.
    out = tmp_path / "out.pdf"
    conv._text_to_pdf_file("café", str(out))
    assert "(café) Tj" in out.read_bytes().decode("latin-1")


def test_decomposed_accent_is_shown_as_one_character(conv, tmp_path):
    out = tmp_path / "out.pdf"
    assert conv._text_to_pdf_file("cafe\u0301", str(out)) == 0
    assert _shown(out) == ["café"]


def test_byte_order_mark_is_not_shown(conv, tmp_path):
    out = tmp_path / "out.pdf"
    assert conv._text_to_pdf_file("\ufeffcafé", str(out)) == 0
    assert _shown(out) == ["café"]


def test_unsupported_characters_become_question_marks(conv, tmp_path):
    out = tmp_path / "out.pdf"
    assert conv._text_to_pdf_file("ok? 日本 é\n\x81", str(out)) == 3
    assert _shown(out) == ["ok? ?? é", "?"]


@pytest.mark.parametrize("method, name", [
    ("_txt_to_pdf", "note.txt"),
    ("_html_to_pdf", "page.html"),
])
@pytest.mark.parametrize("text, warned", [("café", False), ("日本", True)])
def test_conversion_says_when_characters_were_replaced(
        conv, tmp_path, method, name, text, warned):
    source = tmp_path / name
    source.write_text(text, encoding="utf-8")
    conv._source_path = str(source)
    conv._get_output_path = lambda ext: str(tmp_path / f"out.{ext}")
    getattr(conv, method)()
    logged = " ".join(call.args[0] for call in conv._log.call_args_list)
    assert ("2 character(s)" in logged) is warned
