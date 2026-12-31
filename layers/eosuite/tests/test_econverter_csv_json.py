# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eConverter's CSV to JSON keeps line breaks inside a field."""
import json
import types

import pytest

from gui.apps import econverter
from gui.styles import DARK

pytestmark = pytest.mark.gui


@pytest.fixture
def convert(tk_root, tmp_path, monkeypatch):
    """Run "CSV → JSON" as the Convert Now button does; return the preview."""
    dialogs, statuses = [], []
    monkeypatch.setattr(econverter.messagebox, "showerror",
                        lambda title, message: dialogs.append((title, message)))
    app = types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=statuses.append,
    )
    tab = econverter.EConverter(tk_root, app)

    def run(data):
        source = tmp_path / "data.csv"
        source.write_bytes(data.encode("utf-8"))
        tab.conv_var.set("📊 CSV → JSON")
        tab._source_path = str(source)
        tab._convert()
        assert dialogs == []
        assert statuses == ["Converted: 📊 CSV → JSON"]
        return json.loads(tab.preview.get("1.0", "end"))

    yield run
    tab.destroy()


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_line_break_in_a_quoted_field_is_kept(convert, newline):
    lines = ["name,address", 'Asha,"12 Main St', 'Pune"', "Ben,Oslo", ""]
    assert convert(newline.join(lines)) == [
        {"name": "Asha", "address": "12 Main St\nPune"},
        {"name": "Ben", "address": "Oslo"},
    ]


def test_empty_line_in_a_quoted_field_is_kept(convert):
    assert convert('id,note\n1,"first\n\nsecond"\n') == [
        {"id": "1", "note": "first\n\nsecond"},
    ]


def test_line_break_in_a_column_name_is_kept(convert):
    assert convert('id,"price\n(EUR)"\n1,20\n') == [{"id": "1", "price\n(EUR)": "20"}]


def test_fields_without_line_breaks_are_unchanged(convert):
    assert convert('a,b\n1,"x, ""y"""\n2,\n') == [
        {"a": "1", "b": 'x, "y"'},
        {"a": "2", "b": ""},
    ]


def test_blank_lines_around_and_between_rows_are_skipped(convert):
    assert convert("\n\na,b\n\n1,2\n\n3,4\n\n\n") == [
        {"a": "1", "b": "2"},
        {"a": "3", "b": "4"},
    ]
