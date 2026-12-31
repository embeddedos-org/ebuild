# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eConverter's JSON to CSV keeps every key of every object."""
import csv
import io
import json
import types

import pytest

from gui.apps import econverter
from gui.styles import DARK

pytestmark = pytest.mark.gui


@pytest.fixture
def press_convert(tk_root, tmp_path, monkeypatch):
    """Run "JSON → CSV" as the Convert Now button does.

    Returns the preview, the error dialogs and the status bar texts.
    """
    dialogs, statuses = [], []
    monkeypatch.setattr(econverter.messagebox, "showerror",
                        lambda title, message: dialogs.append((title, message)))
    app = types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=statuses.append,
    )
    tab = econverter.EConverter(tk_root, app)

    def run(data):
        source = tmp_path / "data.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        tab.conv_var.set("📊 JSON → CSV")
        tab._source_path = str(source)
        tab._convert()
        return tab.preview.get("1.0", "end").strip(), dialogs, statuses

    yield run
    tab.destroy()


@pytest.fixture
def convert(press_convert):
    """Convert data that must succeed; return the preview."""
    def run(data):
        preview, dialogs, statuses = press_convert(data)
        assert dialogs == []
        assert statuses == ["Converted: 📊 JSON → CSV"]
        return preview

    return run


def _rows(text):
    return list(csv.reader(io.StringIO(text)))


def test_key_missing_from_the_first_object_gets_a_column(convert):
    text = convert([
        {"name": "Asha", "city": "Pune"},
        {"name": "Ben", "city": "Oslo", "email": "ben@example.com"},
    ])
    assert _rows(text) == [
        ["name", "city", "email"],
        ["Asha", "Pune", ""],
        ["Ben", "Oslo", "ben@example.com"],
    ]


def test_columns_are_in_the_order_the_keys_first_appear(convert):
    text = convert([{"b": 1}, {"c": 2, "a": 3}, {"a": 4, "d": 5, "b": 6}])
    assert _rows(text) == [
        ["b", "c", "a", "d"],
        ["1", "", "", ""],
        ["", "2", "3", ""],
        ["6", "", "4", "5"],
    ]


def test_first_object_empty(convert):
    assert _rows(convert([{}, {"name": "Asha", "age": 30}]))[0] == ["name", "age"]


def test_objects_with_the_same_keys_are_unchanged(convert):
    text = convert([{"name": "Asha", "age": 30}, {"age": 25, "name": "Ben"}])
    assert _rows(text) == [["name", "age"], ["Asha", "30"], ["Ben", "25"]]


def test_key_missing_from_a_later_object_is_left_empty(convert):
    text = convert([{"name": "Asha", "age": 30}, {"name": "Ben"}])
    assert _rows(text) == [["name", "age"], ["Asha", "30"], ["Ben", ""]]


@pytest.mark.parametrize("data", [{"name": "Asha"}, []])
def test_no_array_or_an_empty_one_gives_a_message(press_convert, data):
    preview, _, _ = press_convert(data)
    assert preview == "Error: JSON must be an array of objects"


@pytest.mark.parametrize("data", [["Asha"], [{"name": "Asha"}, 5], [{"name": "Asha"}, None]])
def test_array_with_something_else_is_reported_as_an_error(press_convert, data):
    preview, dialogs, statuses = press_convert(data)
    assert preview == "Error: JSON must be an array of objects"
    assert dialogs == [("Conversion Error", "JSON must be an array of objects")]
    assert statuses == []
