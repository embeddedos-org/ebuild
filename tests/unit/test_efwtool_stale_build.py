# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A cached efwtool is brought up to date before it packs an image.

find_efwtool() built eFirmware's tool once and then returned that binary for
ever. After `ebuild repos update` pulled a new eFirmware -- a changed header
layout, say -- `ebuild package` kept packing with the old tool, so the image
carried a header the current eFirmware and eBoot do not read.
"""

import os
import subprocess

from ebuild.build import firmware_image
from ebuild.build.firmware_image import find_efwtool


def _cached_tool(tmp_path):
    root = tmp_path / "efirmware"
    root.mkdir()
    (root / "CMakeLists.txt").write_text("project(efw)\n")
    tool = root / "_ebuild" / "tools" / "efwtool"
    tool.parent.mkdir(parents=True)
    tool.write_bytes(b"\x7fELF")
    os.chmod(tool, 0o755)
    return root, tool


def _which(name):
    return "/usr/bin/cmake" if name == "cmake" else None


def test_a_cached_tool_is_rebuilt_from_the_current_sources(tmp_path, monkeypatch):
    root, tool = _cached_tool(tmp_path)
    calls = []
    monkeypatch.setattr(firmware_image.shutil, "which", _which)
    monkeypatch.setattr(
        firmware_image.subprocess, "run",
        lambda argv, **kw: calls.append(argv) or subprocess.CompletedProcess(argv, 0),
    )

    assert find_efwtool(tmp_path) == tool
    assert [argv[:3] for argv in calls] == [
        ["cmake", "--build", str(root / "_ebuild")],
    ]


def test_a_cached_tool_that_no_longer_builds_is_not_used(tmp_path, monkeypatch):
    _cached_tool(tmp_path)

    def fail(argv, **kw):
        raise subprocess.CalledProcessError(1, argv)

    monkeypatch.setattr(firmware_image.shutil, "which", _which)
    monkeypatch.setattr(firmware_image.subprocess, "run", fail)

    assert find_efwtool(tmp_path) is None


def test_without_cmake_the_cached_tool_is_still_used(tmp_path, monkeypatch):
    _, tool = _cached_tool(tmp_path)
    monkeypatch.setattr(firmware_image.shutil, "which", lambda name: None)

    assert find_efwtool(tmp_path) == tool
