# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that cleaning the temp folder spares the running program's files.

A PyInstaller one-file program runs from a folder in the temp folder and
names it in sys._MEIPASS. Everything here is in pytest's temporary directory.
"""
import os
import sys

from gui.apps.ecleaner import ECleaner


def _temp_folder(tmp_path):
    own = tmp_path / "_MEI12345"
    own.mkdir()
    (own / "init.tcl").write_text("needed")
    old = tmp_path / "leftover"
    old.mkdir()
    (old / "old.tmp").write_bytes(b"x" * 10)
    return own


def test_own_files_survive_a_clean(tmp_path, monkeypatch):
    own = _temp_folder(tmp_path)
    monkeypatch.setattr(sys, "_MEIPASS", str(own), raising=False)
    cleaner = ECleaner.__new__(ECleaner)
    assert cleaner._clean_dir(str(tmp_path)) == 10
    assert (own / "init.tcl").read_text() == "needed"
    assert os.listdir(tmp_path) == ["_MEI12345"]


def test_run_from_source_cleans_everything(tmp_path, monkeypatch):
    _temp_folder(tmp_path)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    ECleaner.__new__(ECleaner)._clean_dir(str(tmp_path))
    assert os.listdir(tmp_path) == []
