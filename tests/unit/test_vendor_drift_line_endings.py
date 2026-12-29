# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""scripts/check_vendor_drift.py must not report line endings as drift.

The vendored copy under core/ is checked out with this repository's
.gitattributes, which pins *.yaml to LF. The upstream copy the script fetched
was checked out with no attributes at all, so under core.autocrlf=true (the
Windows default) every YAML file came out CRLF there and LF here, and each was
counted as drifted: 63 false positives on the two pinned snapshots.
"""

import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "check_vendor_drift.py"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def _load():
    spec = importlib.util.spec_from_file_location("check_vendor_drift", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def autocrlf(monkeypatch):
    """Make every git the script starts behave as a Windows checkout."""
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.autocrlf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")


def _upstream(tmp_path):
    """A one-commit upstream holding an LF YAML file, and its revision."""
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-q")
    (origin / "board.yaml").write_bytes(b"name: demo\nflash: 1M\n")
    _git(origin, "add", "board.yaml")
    _git(origin, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=origin, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    return origin, revision


def test_upstream_yaml_is_checked_out_with_the_local_line_endings(tmp_path, autocrlf):
    drift = _load()
    origin, revision = _upstream(tmp_path)
    dest = tmp_path / "upstream"
    dest.mkdir()

    drift.fetch_upstream(origin.as_uri(), revision, dest)

    assert (dest / "board.yaml").read_bytes() == b"name: demo\nflash: 1M\n"


def test_an_identical_yaml_snapshot_has_no_drift(tmp_path, autocrlf):
    drift = _load()
    origin, revision = _upstream(tmp_path)
    dest = tmp_path / "upstream"
    dest.mkdir()
    local = tmp_path / "local"
    local.mkdir()
    # What this repository's checkout holds: *.yaml text eol=lf.
    (local / "board.yaml").write_bytes(b"name: demo\nflash: 1M\n")

    drift.fetch_upstream(origin.as_uri(), revision, dest)
    drifted, only_here, only_upstream = drift.compare(local, dest)

    assert drifted == []
    assert (only_here, only_upstream) == (0, 0)
