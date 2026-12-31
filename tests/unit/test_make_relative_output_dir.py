# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""make output must land in the build directory when that is a relative path.

KernelBuilder and the NuttX firmware build run ``make -C <source> O=<dir>``.
make enters the source directory first, so with the CLI's default build
directory (``_build``) the relative ``O=`` was created inside the source tree,
while the caller was given a path under ``_build`` that stayed empty.
"""

import os
import shutil
from types import SimpleNamespace

import pytest

from ebuild.firmware import firmware
from ebuild.firmware.firmware import FirmwareBuilder
from ebuild.system import kernel
from ebuild.system.kernel import KernelBuilder


def _record(monkeypatch, module):
    calls = []

    def fake_run(cmd, **_kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    return calls


def _values(calls, name):
    return [arg.split("=", 1)[1] for cmd in calls for arg in cmd
            if arg.startswith(name + "=")]


def test_kernel_steps_pass_absolute_directories(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = _record(monkeypatch, kernel)
    builder = KernelBuilder(kernel.Path("_build"))

    builder.configure(kernel.Path("linux"))
    builder.build(kernel.Path("linux"))
    builder.build_modules(kernel.Path("linux"), kernel.Path("out"))

    expected = os.path.join(os.getcwd(), "_build", "kernel")
    assert _values(calls, "O") == [expected] * 4
    assert _values(calls, "INSTALL_MOD_PATH") == [os.path.join(os.getcwd(), "out")]


def test_nuttx_passes_an_absolute_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = _record(monkeypatch, firmware)

    FirmwareBuilder(firmware.Path("_build")).build(
        firmware.Path("nuttx"), rtos="nuttx")

    assert _values(calls, "O") == [
        os.path.join(os.getcwd(), "_build", "firmware", "nuttx")]


@pytest.mark.skipif(not shutil.which("make"), reason="needs make")
def test_the_kernel_image_is_where_get_image_path_says(tmp_path, monkeypatch):
    source = tmp_path / "linux"
    source.mkdir()
    (source / "Makefile").write_text(
        "Image:\n"
        "\t@mkdir -p '$(O)/arch/arm64/boot'\n"
        "\t@echo image > '$(O)/arch/arm64/boot/Image'\n"
    )
    monkeypatch.chdir(tmp_path)
    builder = KernelBuilder(kernel.Path("_build"))

    builder.build(kernel.Path("linux"))

    assert builder.get_image_path().is_file()
    assert not (source / "_build").exists()
