# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`install.sh --check` must fail when ebuild is not installed.

It printed "ebuild not found on PATH" and then exited 0, so a script or CI
step that ran the check to verify an installation always saw success.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

INSTALLER = Path(__file__).resolve().parents[2] / "install.sh"
BASH = shutil.which("bash")


def _bash_runs():
    if BASH is None:
        return False
    # On Windows, bash may be the WSL launcher with no distribution behind it.
    probe = subprocess.run([BASH, "-c", "echo ok"], capture_output=True, text=True)
    return probe.stdout.strip() == "ok"


pytestmark = pytest.mark.skipif(not _bash_runs(), reason="needs bash")


def _executable(path, body):
    path.write_bytes(("#!/bin/bash\n" + body).encode())
    path.chmod(0o755)


def _check(tmp_path):
    env = dict(os.environ)
    # bash builtins are enough for the failing path; keep only the test's bin.
    env["PATH"] = str(tmp_path)
    return subprocess.run(
        [BASH, INSTALLER.as_posix(), "--check"],
        capture_output=True, text=True, encoding="utf-8", check=False, env=env,
    )


def test_check_fails_without_ebuild(tmp_path):
    # `dirname` is the one program the script needs before the check.
    _executable(tmp_path / "dirname", 'echo "${1%/*}"\n')

    result = _check(tmp_path)

    assert "ebuild not found on PATH" in result.stdout
    assert result.returncode == 1


def test_check_passes_with_ebuild(tmp_path):
    _executable(tmp_path / "dirname", 'echo "${1%/*}"\n')
    _executable(tmp_path / "which", 'echo "$1"\n')
    _executable(tmp_path / "ebuild", 'echo "ebuild, version 9.9"\n')

    result = _check(tmp_path)

    assert "version 9.9" in result.stdout
    assert result.returncode == 0
