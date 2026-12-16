# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""check_vendor_drift.py must report on a stdout that is not UTF-8.

Each snapshot's heading has box-drawing and arrow characters. A piped stdout
on Windows uses the ANSI code page, so printing the first heading raised
UnicodeEncodeError and nothing was checked.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_vendor_drift.py"


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_the_report_survives_a_cp1252_stdout(tmp_path):
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    (upstream / "a.c").write_bytes(b"int a;\n")

    def git(*args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
            cwd=upstream, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    git("add", "a.c")
    git("commit", "-q", "-m", "init")

    # The script works on the repository it is in, so give it a small one.
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "core" / "lib").mkdir(parents=True)
    (repo / "core" / "lib" / "a.c").write_bytes(b"int changed;\n")
    shutil.copy(SCRIPT, repo / "scripts")
    (repo / "core" / "UPSTREAM.yaml").write_text(
        "- path: core/lib\n"
        f"  repository: {upstream.as_posix()}\n"
        f"  revision: {git('rev-parse', 'HEAD')}\n"
        "  baseline_drift: 0\n")

    result = subprocess.run(
        [sys.executable, str(repo / "scripts" / SCRIPT.name)],
        capture_output=True, check=False,
        env=dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"))

    assert b"UnicodeEncodeError" not in result.stderr
    assert b"FAIL: drift grew from 0 to 1." in result.stdout
    assert result.returncode == 1
