# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An image is only reported as made when it was, and says when it is blank."""

import subprocess

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli
from ebuild.system import image
from ebuild.system.image import ImageBuilder, ImageError


class RecordingLog:
    def __init__(self):
        self.warnings = []

    def step(self, _msg):
        pass

    def warning(self, msg):
        self.warnings.append(msg)


@pytest.fixture
def tools_ok(monkeypatch):
    """Every external tool is present and succeeds, except dd (so the file is
    really created by the Python fallback)."""
    def run(cmd, **_kwargs):
        if cmd[0] in ("dd", "fsutil"):
            raise FileNotFoundError(cmd[0])
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(image, "IS_WINDOWS", False)
    monkeypatch.setattr(image, "_has_command", lambda name: True)
    monkeypatch.setattr(image.subprocess, "run", run)


@pytest.mark.parametrize("fmt,blank", [("raw", True), ("qcow2", True), ("ext4", False)])
def test_formats_that_omit_the_rootfs_say_so(tmp_path, tools_ok, fmt, blank):
    log = RecordingLog()
    ImageBuilder(tmp_path, log=log).create(tmp_path, image_format=fmt, image_size_mb=1)
    assert any("blank" in w for w in log.warnings) is blank


@pytest.mark.parametrize("size", [0, -5])
@pytest.mark.parametrize("fmt", ["raw", "qcow2", "ext4"])
def test_non_positive_size_is_rejected(tmp_path, tools_ok, fmt, size):
    with pytest.raises(ImageError, match="size must be positive"):
        ImageBuilder(tmp_path).create(tmp_path, image_format=fmt, image_size_mb=size)


def test_ext4_without_mkfs_leaves_no_file(tmp_path, tools_ok, monkeypatch):
    monkeypatch.setattr(image, "_has_command", lambda name: False)
    with pytest.raises(ImageError, match="mkfs.ext4 not found"):
        ImageBuilder(tmp_path).create(tmp_path, image_format="ext4", image_size_mb=1)
    assert list((tmp_path / "images").iterdir()) == []


def test_ext4_leaves_no_file_when_mkfs_cannot_be_started(tmp_path, tools_ok, monkeypatch):
    def run(cmd, **_kwargs):
        raise PermissionError(cmd[0])

    monkeypatch.setattr(ImageBuilder, "_create_empty_image",
                        lambda self, output, size_mb: output.write_bytes(b"\0"))
    monkeypatch.setattr(image.subprocess, "run", run)
    with pytest.raises(ImageError, match="mkfs.ext4"):
        ImageBuilder(tmp_path).create(tmp_path, image_format="ext4", image_size_mb=1)
    assert list((tmp_path / "images").iterdir()) == []


def test_system_command_exits_nonzero_for_a_zero_size(tmp_path):
    result = CliRunner().invoke(cli, [
        "system", "--build-dir", str(tmp_path / "b"), "--format", "raw", "--size", "0"])
    assert result.exit_code == 1, result.output
