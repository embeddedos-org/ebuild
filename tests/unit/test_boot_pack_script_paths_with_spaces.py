# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""pack_image.sh must pack a firmware file whose path contains a space.

``ebuild build`` runs the script with the absolute path of the firmware in
the build directory. The script used ``$FIRMWARE`` unquoted, so a project
under a directory such as ``My Projects`` was split into two words:
``sha256sum`` failed on both halves, the ``>`` redirection was ambiguous, and
``set -e`` stopped the script before the image was packed.
"""

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ebuild.eos_ai.eos_boot_integrator import EosBootIntegrator


def _bash() -> str:
    bash = shutil.which("bash")
    if bash is None or subprocess.run([bash, "-c", "command -v sha256sum"],
                                      capture_output=True).returncode:
        pytest.skip("needs bash with sha256sum")
    return bash


def test_firmware_path_with_a_space_is_packed(tmp_path: Path) -> None:
    bash = _bash()
    boot_yaml = tmp_path / "boot.yaml"
    boot_yaml.write_text("boot:\n  board: demo\n  flash_size: 1048576\n",
                         encoding="utf-8")
    script = EosBootIntegrator(str(tmp_path / "gen")).generate_from_boot_yaml(
        str(boot_yaml))["pack_script"]

    build = tmp_path / "My Projects" / "build"
    build.mkdir(parents=True)
    firmware = build / "app.bin"
    firmware.write_bytes(b"firmware")

    # Fed on stdin with "\n" endings, so only the script's quoting is tested
    # here, not the line endings it is written with on Windows.
    body = script.read_bytes().replace(b"\r\n", b"\n")
    result = subprocess.run(
        # The script calls python3; a function runs this interpreter instead,
        # so the test does not depend on what python3 means on the host.
        [bash, "-c", 'python3() { "$PY" "$@"; }; eval "$(cat)"', "pack",
         firmware.as_posix()],
        input=body, capture_output=True, cwd=str(build),
        env={**os.environ, "PY": sys.executable},
    )

    assert result.returncode == 0, result.stderr.decode(errors="replace")
    packed = (build / "app.signed.bin").read_bytes()
    assert packed.endswith(b"firmware")
    assert hashlib.sha256(b"firmware").digest() in packed
    assert (build / "app.bin.sha256").is_file()
