# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eCleaner counts only what it deleted.

Everything here happens in pytest's temporary directory. Files in use are
imitated by making the delete call fail, which works on every platform.
"""
import os
import shutil

import pytest

from gui.apps import ecleaner
from gui.apps.ecleaner import ECleaner


@pytest.fixture
def cleaner():
    return ECleaner.__new__(ECleaner)


def _write(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def test_deleted_folder_counts_in_full(cleaner, tmp_path):
    _write(tmp_path / "old" / "a.bin", 300)
    _write(tmp_path / "b.bin", 20)
    assert cleaner._clean_dir(str(tmp_path)) == 320
    assert os.listdir(tmp_path) == []


def test_locked_folder_counts_nothing(cleaner, tmp_path, monkeypatch):
    _write(tmp_path / "in_use" / "a.bin", 300)
    monkeypatch.setattr(ecleaner.shutil, "rmtree", lambda *args, **kwargs: None)
    assert cleaner._clean_dir(str(tmp_path)) == 0


def test_partly_deleted_folder_counts_the_deleted_part(cleaner, tmp_path, monkeypatch):
    _write(tmp_path / "mixed" / "free.bin", 100)
    _write(tmp_path / "mixed" / "in_use.bin", 300)
    monkeypatch.setattr(
        ecleaner.shutil, "rmtree",
        lambda path, **kwargs: os.remove(os.path.join(path, "free.bin")),
    )
    assert cleaner._clean_dir(str(tmp_path)) == 100


def test_locked_python_cache_counts_nothing(cleaner, tmp_path, monkeypatch):
    _write(tmp_path / "gui" / "apps" / "__pycache__" / "m.pyc", 50)
    monkeypatch.setattr(ecleaner, "__file__", str(tmp_path / "gui" / "apps" / "e.py"))
    rmtree = shutil.rmtree
    monkeypatch.setattr(ecleaner.shutil, "rmtree", lambda *args, **kwargs: None)
    assert cleaner._clean_pycache() == 0
    monkeypatch.setattr(ecleaner.shutil, "rmtree", rmtree)
    assert cleaner._clean_pycache() == 50


def test_locked_log_file_counts_nothing(cleaner, tmp_path, monkeypatch):
    _write(tmp_path / "busy.log", 70)
    _write(tmp_path / "done.log", 5)
    monkeypatch.setattr(ecleaner.tempfile, "gettempdir", lambda: str(tmp_path))
    remove = os.remove

    def fail_for_busy(path):
        if path.endswith("busy.log"):
            raise PermissionError(path)
        remove(path)

    monkeypatch.setattr(ecleaner.os, "remove", fail_for_busy)
    assert cleaner._clean_logs() == 5
