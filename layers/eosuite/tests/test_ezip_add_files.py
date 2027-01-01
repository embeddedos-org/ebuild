# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that eZip compresses the files that Add Files puts in a ZIP.

Add Files opened the archive without a compression method, so the files
were stored at full size, while Create Zip compressed the same files.

ezip.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed).
"""

import importlib.util
import os
import sys
import types
import zipfile
from unittest import mock

import pytest

_EZIP = os.path.join(os.path.dirname(__file__), "..", "gui", "apps", "ezip.py")
TEXT = b"the same line of text, again and again\n" * 2500  # 97,500 bytes


class _Frame:
    def __init__(self, *args, **kwargs):
        pass


class _Tree:
    """The file list: keeps the rows the app puts in it."""

    def __init__(self):
        self.rows = []

    def get_children(self):
        return tuple(range(len(self.rows)))

    def delete(self, *items):
        self.rows = []

    def insert(self, parent, index, values=()):
        self.rows.append(tuple(values))


@pytest.fixture
def ezip():
    tkinter = types.ModuleType("tkinter")
    tkinter.END = "end"
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    filedialog = types.ModuleType("tkinter.filedialog")
    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.showerror = mock.Mock()
    messagebox.showinfo = mock.Mock()
    tkinter.ttk, tkinter.filedialog, tkinter.messagebox = ttk, filedialog, messagebox
    stubs = {
        "tkinter": tkinter,
        "tkinter.ttk": ttk,
        "tkinter.filedialog": filedialog,
        "tkinter.messagebox": messagebox,
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("ezip_add_files", _EZIP)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    app = module.EZip.__new__(module.EZip)
    app.app = mock.Mock()
    app.tree = _Tree()
    app.info_label = mock.Mock()
    app._archive_path = None
    app.dialogs = filedialog
    yield app
    messagebox.showerror.assert_not_called()


def _file(folder, name, data=TEXT):
    path = folder / name
    path.write_bytes(data)
    return str(path)


def _create_zip(ezip, archive, *files):
    """Press Create Zip: choose the files, then the archive's name."""
    ezip.dialogs.askopenfilenames = lambda **kwargs: files
    ezip.dialogs.asksaveasfilename = lambda **kwargs: str(archive)
    ezip._create_zip()


def _add_files(ezip, *files):
    """Press Add Files and choose the files."""
    ezip.dialogs.askopenfilenames = lambda **kwargs: files
    ezip._add_files()


def _entries(archive):
    with zipfile.ZipFile(archive) as zf:
        return {i.filename: i for i in zf.infolist()}


def test_added_file_is_compressed(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt"))
    _add_files(ezip, _file(tmp_path, "second.txt"))
    second = _entries(archive)["second.txt"]
    assert second.compress_type == zipfile.ZIP_DEFLATED
    assert second.file_size == len(TEXT)
    assert second.compress_size < len(TEXT) // 10


def test_added_file_takes_the_room_a_created_one_does(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt"))
    _add_files(ezip, _file(tmp_path, "second.txt"))
    entries = _entries(archive)
    assert entries["second.txt"].compress_size == entries["first.txt"].compress_size


def test_list_shows_the_compressed_size(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt"))
    _add_files(ezip, _file(tmp_path, "second.txt"))
    rows = {row[0]: row for row in ezip.tree.rows}
    assert sorted(rows) == ["first.txt", "second.txt"]
    name, size, compressed, kind = rows["second.txt"]
    assert size == "97,500"
    assert compressed == rows["first.txt"][2]
    assert compressed != size


def test_archive_does_not_grow_by_the_full_file(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt"))
    before = archive.stat().st_size
    _add_files(ezip, _file(tmp_path, "second.txt"))
    assert archive.stat().st_size - before < len(TEXT) // 10


def test_several_files_added_at_once_are_all_compressed(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt"))
    _add_files(ezip, _file(tmp_path, "b.txt"), _file(tmp_path, "c.txt"))
    entries = _entries(archive)
    for name in ("b.txt", "c.txt"):
        assert entries[name].compress_type == zipfile.ZIP_DEFLATED


def test_added_file_reads_back_the_same(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt", b"FIRST"))
    _add_files(ezip, _file(tmp_path, "second.txt"))
    with zipfile.ZipFile(archive) as zf:
        assert zf.testzip() is None
        assert zf.read("first.txt") == b"FIRST"
        assert zf.read("second.txt") == TEXT


def test_entries_already_in_the_archive_are_not_rewritten(ezip, tmp_path):
    archive = tmp_path / "stored.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("old.txt", TEXT)
    ezip._open_archive_file(str(archive))
    _add_files(ezip, _file(tmp_path, "new.txt"))
    entries = _entries(archive)
    assert entries["old.txt"].compress_type == zipfile.ZIP_STORED
    assert entries["old.txt"].compress_size == len(TEXT)
    assert entries["new.txt"].compress_type == zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(archive) as zf:
        assert zf.read("old.txt") == TEXT


def test_status_bar_reports_the_added_files(ezip, tmp_path):
    archive = tmp_path / "work.zip"
    _create_zip(ezip, archive, _file(tmp_path, "first.txt"))
    _add_files(ezip, _file(tmp_path, "second.txt"))
    ezip.app.set_status.assert_called_with("Files added to archive")
