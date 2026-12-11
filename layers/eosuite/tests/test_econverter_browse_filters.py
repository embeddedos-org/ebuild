# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests for the file-type filters eConverter's Browse button passes to the
open-file dialog.

econverter.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed). The stand-in records the
``filetypes`` each ``askopenfilename()`` call receives.
"""

import copy
import importlib.util
import os
import sys
import types
from unittest import mock

import pytest

_ECONVERTER = os.path.join(
    os.path.dirname(__file__), "..", "gui", "apps", "econverter.py"
)
ALL_FILES = ("All files", "*.*")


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
def econverter():
    dialog_calls = []

    def askopenfilename(**kwargs):
        # Copy: the dialog gets the list as it is at the time of the call.
        dialog_calls.append(list(kwargs.get("filetypes", [])))
        return ""

    tkinter = types.ModuleType("tkinter")
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    filedialog = types.ModuleType("tkinter.filedialog")
    filedialog.askopenfilename = askopenfilename
    messagebox = types.ModuleType("tkinter.messagebox")
    tkinter.ttk, tkinter.filedialog, tkinter.messagebox = ttk, filedialog, messagebox
    stubs = {
        "tkinter": tkinter,
        "tkinter.ttk": ttk,
        "tkinter.filedialog": filedialog,
        "tkinter.messagebox": messagebox,
    }

    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            "econverter_under_test", _ECONVERTER
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    cls = module.EConverter
    original = copy.deepcopy(cls.FILE_FILTERS)

    def make(conversion_label):
        conv = cls.__new__(cls)
        conv.conv_var = _Var(conversion_label)
        conv.src_var = _Var()
        conv._source_path = None
        return conv

    return types.SimpleNamespace(
        cls=cls, make=make, calls=dialog_calls, original=original
    )


def _label(cls, src_type):
    return next(c[0] for c in cls.CONVERSIONS if c[2] == src_type)


def test_repeated_browse_offers_all_files_once(econverter):
    conv = econverter.make(_label(econverter.cls, "csv"))
    for _ in range(3):
        conv._browse()
    expected = [("CSV files", "*.csv"), ALL_FILES]
    assert econverter.calls == [expected, expected, expected]


def test_browse_leaves_class_filters_unchanged(econverter):
    src_types = ("docx", "image", "txt", "json", "b64")
    for src_type in src_types:
        econverter.make(_label(econverter.cls, src_type))._browse()
        econverter.make(_label(econverter.cls, src_type))._browse()
    # Without this the assertion below holds vacuously: a _browse() that opens
    # no dialog at all cannot change FILE_FILTERS either.
    assert len(econverter.calls) == 2 * len(src_types)
    assert econverter.cls.FILE_FILTERS == econverter.original


def test_conversions_sharing_a_source_type_do_not_add_up(econverter):
    # Several conversions read .txt files; each Browse should show the same list.
    labels = [c[0] for c in econverter.cls.CONVERSIONS if c[2] == "txt"]
    assert len(labels) > 1
    for label in labels:
        econverter.make(label)._browse()
    expected = [("Text files", "*.txt"), ALL_FILES]
    # Compare the whole list rather than all(...) over it: an empty
    # econverter.calls would satisfy all(...) vacuously, so a _browse() that
    # opened no dialog would pass this test.
    assert econverter.calls == [expected] * len(labels)


def test_every_source_type_gets_its_filter_then_all_files(econverter):
    for src_type, filters in econverter.original.items():
        if not any(c[2] == src_type for c in econverter.cls.CONVERSIONS):
            continue
        econverter.calls.clear()
        econverter.make(_label(econverter.cls, src_type))._browse()
        assert econverter.calls == [list(filters) + [ALL_FILES]]
