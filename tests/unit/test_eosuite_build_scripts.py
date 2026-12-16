# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The EoSuite build scripts must say why they stopped.

Both run under ``set -e``. Without Python the lookup itself failed, so the
script ended before its "Python 3 not found" message. A failed pip install
ended it too, with pip's error sent to /dev/null.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

EOSUITE = Path(__file__).resolve().parents[2] / "layers" / "eosuite"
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



@pytest.fixture(params=["build_linux.sh", "build_macos.sh"])
def build(request, tmp_path):
    """Run a copy of the script with only tmp_path/bin on PATH."""
    script = tmp_path / request.param
    script.write_bytes((EOSUITE / request.param).read_bytes().replace(b"\r\n", b"\n"))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    # The scripts look up their own directory first.
    _executable(bin_dir / "dirname", 'echo "${1%/*}"\n')

    def run():
        return subprocess.run(
            [BASH, script.as_posix()],
            capture_output=True, text=True, encoding="utf-8", check=False,
            env=dict(os.environ, PATH=str(bin_dir)))

    return run


def test_missing_python_is_reported(build):
    result = build()

    assert "ERROR: Python 3 not found." in result.stdout
    assert result.returncode == 1


def test_a_pip_failure_is_shown(build, tmp_path):
    _executable(
        tmp_path / "bin" / "python3",
        'if [ "$2" = pip ]; then\n'
        '    echo "error: externally-managed-environment" >&2\n'
        "    exit 1\n"
        "fi\n")

    result = build()

    assert "externally-managed-environment" in result.stderr
    assert result.returncode == 1
