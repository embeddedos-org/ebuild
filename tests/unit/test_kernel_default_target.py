# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""KernelBuilder.build() must build the image get_image_path() points at.

The default make target was "Image" for every architecture. x86 has no such
target, so the build failed; arm has one, but get_image_path() returns the
zImage, which had not been built.
"""

import shutil
from types import SimpleNamespace

import pytest

from ebuild.system import kernel
from ebuild.system.kernel import KernelBuilder


@pytest.mark.parametrize("arch, target", [
    ("arm64", "Image"),
    ("riscv", "Image"),
    ("arm", "zImage"),
    ("x86_64", "bzImage"),
    ("mips", "vmlinux"),
])
def test_default_target_matches_the_reported_image(tmp_path, monkeypatch, arch, target):
    calls = []

    def fake_run(cmd, **_kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(kernel.subprocess, "run", fake_run)
    builder = KernelBuilder(tmp_path / "build")

    builder.build(tmp_path, arch=arch)

    assert calls[0][-1] == target == builder.get_image_path(arch).name


@pytest.mark.skipif(not shutil.which("make"), reason="needs make")
def test_an_x86_kernel_builds_without_naming_a_target(tmp_path):
    source = tmp_path / "linux"
    source.mkdir()
    # As in arch/x86/Makefile: bzImage exists, Image does not.
    (source / "Makefile").write_text(
        "bzImage:\n"
        "\t@mkdir -p '$(O)/arch/x86/boot'\n"
        "\t@echo image > '$(O)/arch/x86/boot/bzImage'\n"
    )
    builder = KernelBuilder(tmp_path / "build")

    builder.build(source, arch="x86_64")

    assert builder.get_image_path("x86_64").is_file()
