# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A moved or packaged SDK must describe itself, not the machine that built it.

``environment-setup`` and ``environment-setup.bat`` recorded the absolute path
of the build directory. ``ebuild package-deliverable`` copies the SDK into a
ZIP whose README says to source ``sdk/environment-setup``, so on any other
machine CMAKE_TOOLCHAIN_FILE named a file that does not exist.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ebuild.sdk_generator import generate_sdk


def _moved_sdk(tmp_path: Path) -> Path:
    built = Path(generate_sdk("stm32f4", str(tmp_path / "build")))
    moved = tmp_path / "customer site" / "sdk"
    moved.parent.mkdir()
    shutil.move(str(built), str(moved))
    return moved


def _bash() -> str:
    bash = shutil.which("bash")
    if bash is None or subprocess.run([bash, "-c", "exit 0"], capture_output=True).returncode:
        pytest.skip("needs a working bash")
    return bash


def test_sourced_script_points_at_the_moved_sdk(tmp_path: Path) -> None:
    moved = _moved_sdk(tmp_path)
    proc = subprocess.run(
        [_bash(), "-c", '. "./environment-setup" >/dev/null && echo "$CMAKE_TOOLCHAIN_FILE"'],
        cwd=moved, capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert os.path.samefile(proc.stdout.strip(), moved / "toolchain.cmake")


@pytest.mark.skipif(os.name != "nt", reason="environment-setup.bat is for cmd.exe")
def test_batch_file_points_at_the_moved_sdk(tmp_path: Path) -> None:
    moved = _moved_sdk(tmp_path)
    caller = tmp_path / "caller.bat"
    caller.write_text(
        f'@call "{moved}\\environment-setup.bat" >nul\n@echo %CMAKE_TOOLCHAIN_FILE%\n'
    )
    proc = subprocess.run(
        ["cmd", "/c", str(caller)], capture_output=True, text=True, timeout=60
    )
    assert os.path.samefile(proc.stdout.strip(), moved / "toolchain.cmake")


def test_scripts_keep_their_platform_line_endings(tmp_path: Path) -> None:
    sdk = Path(generate_sdk("stm32f4", str(tmp_path)))
    assert b"\r" not in (sdk / "environment-setup").read_bytes()
    batch = (sdk / "environment-setup.bat").read_bytes()
    assert b"\r\r" not in batch
    assert batch.count(b"\r\n") == batch.count(b"\n")
