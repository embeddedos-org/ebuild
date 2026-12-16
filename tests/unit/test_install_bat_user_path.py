# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""install.bat must append to the user's PATH, not replace it.

The registry value was read and used inside one parenthesised block. cmd
expands every ``%VAR%`` in a block before it runs any of it, so ``%USER_PATH%``
was still empty when ``setx PATH "%USER_PATH%;<Scripts>"`` ran: the user's
PATH became ``;<Scripts>`` and every other entry was lost.

The step is run in cmd with the registry read and ``setx`` replaced, so no
test here can touch the real PATH.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

INSTALLER = Path(__file__).resolve().parents[2] / "install.bat"

pytestmark = pytest.mark.skipif(os.name != "nt", reason="runs cmd.exe")


def _run_path_step(tmp_path, user_path):
    """Run install.bat's step 4 and return (setx value or None, output)."""
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    (scripts / "ebuild.exe").write_bytes(b"")
    reg_output = tmp_path / "reg.txt"
    reg_output.write_text(
        "\nHKEY_CURRENT_USER\\Environment\n"
        + (f"    PATH    REG_EXPAND_SZ    {user_path}\n" if user_path else ""),
        encoding="ascii",
    )

    text = INSTALLER.read_text(encoding="utf-8")
    step = text[text.index("REM Step 4"):text.index("\n:verify\n") + 1]
    step, setx = re.subn(r"setx (PATH .*?) >nul 2>&1", r"echo SETX \1", step)
    step, reg = re.subn(
        r"reg query HKCU\\Environment /v PATH",
        lambda _m: f'type "{reg_output}"', step,
    )
    assert setx == 1 and reg == 1, "install.bat changed; do not run it unpatched"
    assert not re.search(r"(?m)^\s*setx ", step)

    batch = tmp_path / "step4.bat"
    batch.write_text(
        # Step 3's `where ebuild` failed, or step 4 would not be reached.
        "@echo off\nsetlocal\ncmd /c exit 1\n"
        + re.sub(r"(?m)^\s*for /f \"delims=\".*$",
                 lambda _m: f'set "SCRIPTS_DIR={scripts}"', step)
        + ":verify\nendlocal\n",
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if k.upper() != "USER_PATH"}
    result = subprocess.run(
        ["cmd.exe", "/d", "/c", str(batch)],
        capture_output=True, text=True, check=False, env=env,
    )
    match = re.search(r'SETX PATH "(.*)"', result.stdout)
    return (match.group(1) if match else None), result.stdout, scripts


def test_existing_user_path_is_kept(tmp_path):
    value, _out, scripts = _run_path_step(
        tmp_path, r"C:\Tools;%USERPROFILE%\bin;C:\Program Files (x86)\Git")

    assert value == (
        r"C:\Tools;%USERPROFILE%\bin;C:\Program Files (x86)\Git" f";{scripts}")


def test_scripts_dir_already_on_the_path_is_not_added_again(tmp_path):
    value, out, _ = _run_path_step(
        tmp_path, f"C:\\Tools;{tmp_path / 'Scripts'}")

    assert value is None
    assert "Already in PATH" in out


def test_a_user_without_a_path_gets_only_the_scripts_dir(tmp_path):
    value, _out, scripts = _run_path_step(tmp_path, "")

    assert value == str(scripts)


def test_a_path_setx_would_truncate_is_left_alone(tmp_path):
    long_path = ";".join(f"C:\\Tools\\dir{n:03d}" for n in range(70))
    assert len(long_path) > 1024

    value, out, scripts = _run_path_step(tmp_path, long_path)

    assert value is None
    assert str(scripts) in out
    assert "too long" in out
