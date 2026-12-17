# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A cross toolchain prefix configures CMake for a bare-metal target.

``ebuild firmware`` passes only ``-DCMAKE_C_COMPILER=arm-none-eabi-gcc``.
CMake then takes the build host as the target system and proves the compiler
works by linking a test executable. arm-none-eabi-gcc cannot link one without
a board's syscalls (``undefined reference to `_exit'``), so configure stopped
with "is not able to compile a simple test program" before any project
source was read: the FreeRTOS and generic backends failed on every project.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import ebuild.firmware.firmware as fw
from ebuild.firmware.firmware import FirmwareBuilder

_BARE_METAL = ["-DCMAKE_SYSTEM_NAME=Generic",
               "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY"]


@pytest.fixture
def cmds(monkeypatch):
    recorded = []

    def fake_run(cmd, **kwargs):
        recorded.append(list(cmd))
        return SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(fw.subprocess, "run", fake_run)
    return recorded


@pytest.mark.parametrize("rtos", ["freertos", "generic"])
def test_cross_prefix_configures_a_bare_metal_cmake_build(tmp_path, cmds, rtos):
    FirmwareBuilder(tmp_path / "b").build(
        tmp_path / "src", rtos=rtos, toolchain="arm-none-eabi-"
    )

    configure = cmds[0]
    for flag in _BARE_METAL:
        assert flag in configure, configure


@pytest.mark.parametrize("rtos", ["freertos", "generic"])
def test_host_compiler_keeps_the_host_system(tmp_path, cmds, rtos):
    FirmwareBuilder(tmp_path / "b").build(tmp_path / "src", rtos=rtos, toolchain="")

    configure = cmds[0]
    assert "-DCMAKE_C_COMPILER=gcc" in configure
    for flag in _BARE_METAL:
        assert flag not in configure, configure
