# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eCleaner counts each log file once.

The temp folder is replaced by pytest's temporary directory.
"""
import types

import pytest

from gui.apps import ecleaner
from gui.apps.ecleaner import ECleaner
from gui.styles import DARK

pytestmark = pytest.mark.gui


def _app(**extra):
    return types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=lambda text: None,
        **extra,
    )


@pytest.fixture
def cleaner(tk_root, tmp_path, monkeypatch):
    temp = tmp_path / "Temp"
    temp.mkdir()
    (temp / "run.log").write_bytes(b"x" * 100)
    (temp / "data.bin").write_bytes(b"x" * 20)
    monkeypatch.setattr(ecleaner.tempfile, "gettempdir", lambda: str(temp))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    tab = ECleaner(tk_root, _app())
    tab._checks["python_cache"].set(False)
    return tab


def test_log_files_are_scanned_once(cleaner):
    assert cleaner._scan_logs() == 100


def test_total_with_temp_files_and_logs(cleaner):
    cleaner._scan()
    assert cleaner._scan_results["temp_files"] == 120
    assert cleaner._scan_results["log_files"] == 100
    assert cleaner.total_label.cget("text") == "Total reclaimable: 120.0 B"


def test_total_with_logs_only(cleaner):
    cleaner._checks["temp_files"].set(False)
    cleaner._scan()
    assert cleaner.total_label.cget("text") == "Total reclaimable: 100.0 B"
