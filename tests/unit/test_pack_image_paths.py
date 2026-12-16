# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The pack script is started in the build directory, from a relative --build-dir."""

import types
from pathlib import Path

from ebuild.cli import commands
from ebuild.cli.logger import Logger


def test_script_and_firmware_exist_from_the_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    build_dir = Path("_build")
    (build_dir / "configs").mkdir(parents=True)
    (build_dir / "configs" / "pack_image.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (build_dir / "firmware.bin").write_bytes(b"\x00")
    calls = []
    # Only the module's own view of os.name: the Windows branch skips packing.
    monkeypatch.setattr(commands, "os", types.SimpleNamespace(name="posix"))
    monkeypatch.setattr(
        commands.subprocess, "run", lambda argv, **kwargs: calls.append((argv, kwargs)))

    commands._run_pack_image(build_dir, Logger())

    (argv, kwargs), = calls
    assert argv[0] == "bash"
    cwd = Path(kwargs["cwd"])
    for path in argv[1:]:
        assert (cwd / path).is_file(), f"{path} does not exist from {cwd}"
