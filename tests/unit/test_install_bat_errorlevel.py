# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""install.bat must act on the result of the `where` it has just run.

Inside a parenthesised block cmd expands ``%ERRORLEVEL%`` before the block
runs, so a check there saw the value from before the ``where`` above it:
``install.bat --check`` reported "[OK] ebuild found" on a machine without
ebuild, and a machine with only ``python3`` was told Python was not found.

PATH holds only System32 and the test's own directory, so no Python and no
pip can be reached and nothing is installed.
"""

import os
import subprocess
from pathlib import Path

import pytest

INSTALLER = Path(__file__).resolve().parents[2] / "install.bat"

pytestmark = pytest.mark.skipif(os.name != "nt", reason="runs cmd.exe")


def _run(bin_dir, *args):
    system32 = os.path.join(os.environ["SystemRoot"], "System32")
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir};{system32}"
    return subprocess.run(
        [os.path.join(system32, "cmd.exe"), "/d", "/c", "call", str(INSTALLER), *args],
        capture_output=True, text=True, check=False, env=env,
    )


def test_check_fails_when_ebuild_is_not_installed(tmp_path):
    result = _run(tmp_path, "--check")

    assert "[FAIL] ebuild not found on PATH" in result.stdout
    assert "[OK]" not in result.stdout
    assert result.returncode == 1


def test_check_passes_when_ebuild_is_installed(tmp_path):
    (tmp_path / "ebuild.bat").write_text("@echo ebuild, version 9.9\n")

    result = _run(tmp_path, "--check")

    assert "[OK] ebuild found" in result.stdout
    assert "version 9.9" in result.stdout
    assert result.returncode == 0


def test_python3_is_used_when_there_is_no_python(tmp_path):
    # A .bat run without `call` ends its caller, so the installer stops here.
    (tmp_path / "python3.bat").write_text("@echo PYTHON3 %1 %2\n")

    result = _run(tmp_path)

    assert "PYTHON3 -m pip" in result.stdout
    assert "Python not found" not in result.stdout


def test_no_python_at_all_is_an_error(tmp_path):
    result = _run(tmp_path)

    assert "[ERROR] Python not found" in result.stdout
    assert result.returncode == 1
