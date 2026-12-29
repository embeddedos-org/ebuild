# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Characterisation tests for ImageBuilder._create_empty_image's fallback.

When the host tool (fsutil on Windows, dd elsewhere) is missing or fails,
the image is created in Python by seeking to the last byte and writing a
single zero. Both platform branches share that fallback.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from ebuild.system import image as image_mod
from ebuild.system.image import ImageBuilder


@pytest.mark.parametrize("is_windows", [True, False])
@pytest.mark.parametrize("error", [
    FileNotFoundError("tool missing"),
    subprocess.CalledProcessError(1, ["tool"]),
])
def test_fallback_creates_file_of_requested_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, is_windows: bool, error: Exception
) -> None:
    monkeypatch.setattr(image_mod, "IS_WINDOWS", is_windows)

    def failing_run(cmd, *args, **kwargs):
        raise error

    monkeypatch.setattr(subprocess, "run", failing_run)
    output = tmp_path / "disk.img"

    ImageBuilder(tmp_path / "_build")._create_empty_image(output, 2)

    assert output.stat().st_size == 2 * 1024 * 1024
    with open(str(output), "rb") as f:
        f.seek(-1, 2)
        assert f.read() == b"\0"
