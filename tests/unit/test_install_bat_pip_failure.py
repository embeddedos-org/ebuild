# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""install.bat must install this checkout, and say so only when pip did.

The source directory was passed as ``"%~dp0"``. That value ends in a
backslash, so the program saw ``\\"``, an escaped quote, and pip received the
path, a quote and ``--quiet`` as one argument. Both pip calls failed, their
stderr went to nul, and the installer still printed "[OK] Python package
installed".

``pip`` is a stand-in on PYTHONPATH and an ``ebuild.bat`` is on PATH, so the
real pip and the installer's PATH step are never reached.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

INSTALLER = Path(__file__).resolve().parents[2] / "install.bat"

pytestmark = pytest.mark.skipif(os.name != "nt", reason="runs cmd.exe")


def _install(tmp_path, exit_codes):
    """Run install.bat with a fake pip; return (result, pip argv lists)."""
    pip = tmp_path / "lib" / "pip"
    pip.mkdir(parents=True)
    log = tmp_path / "calls.jsonl"
    (pip / "__init__.py").write_text("")
    (pip / "__main__.py").write_text(
        "import json, pathlib, sys\n"
        f"log = pathlib.Path({str(log)!r})\n"
        "done = log.read_text().splitlines() if log.exists() else []\n"
        "log.write_text('\\n'.join(done + [json.dumps(sys.argv[1:])]))\n"
        "print('pip says no', file=sys.stderr)\n"
        f"sys.exit({list(exit_codes)!r}[len(done)])\n"
    )
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "ebuild.bat").write_text("@echo ebuild, version 9.9\n")

    system32 = os.path.join(os.environ["SystemRoot"], "System32")
    env = dict(os.environ)
    env["PATH"] = ";".join([str(tools), str(Path(sys.executable).parent), system32])
    env["PYTHONPATH"] = str(tmp_path / "lib")
    result = subprocess.run(
        [os.path.join(system32, "cmd.exe"), "/d", "/c", "call", str(INSTALLER)],
        capture_output=True, text=True, check=False, env=env,
    )
    return result, [json.loads(line) for line in log.read_text().splitlines()]


def test_pip_is_given_the_checkout_directory(tmp_path):
    result, calls = _install(tmp_path, [0])

    assert len(calls) == 1
    command, editable, source, quiet = calls[0]
    assert (command, editable, quiet) == ("install", "-e", "--quiet")
    assert Path(source).resolve() == INSTALLER.parent
    assert "[OK] Python package installed" in result.stdout


def test_the_fallback_is_given_the_same_directory(tmp_path):
    result, calls = _install(tmp_path, [1, 0])

    assert [Path(c[-2]).resolve() for c in calls] == [INSTALLER.parent] * 2
    assert "[OK] Python package installed" in result.stdout


def test_a_failed_install_is_not_reported_as_installed(tmp_path):
    result, calls = _install(tmp_path, [1, 1])

    assert len(calls) == 2
    assert "[OK] Python package installed" not in result.stdout
    assert "[ERROR] Python package failed to install" in result.stdout
    assert "pip says no" in result.stderr
    assert result.returncode == 1
