# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""install.sh must work when pip's own path contains a space.

The installer picks ``$VIRTUAL_ENV/bin/pip`` or ``$HOME/.local/bin/pip`` and
then ran it as an unquoted ``$PIP``. bash splits that on spaces, so a
virtualenv under "my projects" ended with "Python package failed to install".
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


@pytest.mark.parametrize("folder", ["venv", "my projects"])
def test_pip_from_a_venv_is_used(tmp_path, folder):
    bin_dir = tmp_path / folder / "bin"
    bin_dir.mkdir(parents=True)
    _executable(bin_dir / "pip", 'echo "PIP RAN $1 $2"\n')
    _executable(bin_dir / "ebuild", 'echo "ebuild, version 9.9"\n')

    env = dict(os.environ)
    env["VIRTUAL_ENV"] = (tmp_path / folder).as_posix()
    env["HOME"] = tmp_path.as_posix()
    # `ebuild` on PATH, so the installer does not go on to edit shell files.
    env["PATH"] = str(bin_dir) + os.pathsep + env["PATH"]
    result = subprocess.run(
        [BASH, INSTALLER.as_posix()],
        capture_output=True, text=True, encoding="utf-8", check=False, env=env,
    )

    assert "PIP RAN install -e" in result.stdout, result.stdout
    assert result.returncode == 0
    assert "failed to install" not in result.stdout
