# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests for ebuild.system.kernel.KernelBuilder.

``subprocess.run`` is the boundary: the tests record the make invocations
and the environment they receive, and simulate non-zero exits.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import ebuild.system.kernel as kernel
from ebuild.system.kernel import KernelBuilder, KernelError


class _FakeRun:
    def __init__(self, *codes):
        self.codes = list(codes)
        self.calls = []

    def __call__(self, cmd, **kwargs):
        self.calls.append((list(cmd), kwargs.get("env")))
        code = self.codes.pop(0) if self.codes else 0
        return SimpleNamespace(returncode=code, stderr=b"make: *** error")


@pytest.fixture
def fake_run(monkeypatch):
    def install(*codes):
        runner = _FakeRun(*codes)
        monkeypatch.setattr(kernel.subprocess, "run", runner)
        return runner

    return install


@pytest.fixture
def builder(tmp_path):
    return KernelBuilder(tmp_path / "build")


def test_constructor_creates_kernel_output_dir(builder, tmp_path):
    assert builder.kernel_dir == tmp_path / "build" / "kernel"
    assert builder.kernel_dir.is_dir()


# ── configure ───────────────────────────────────────────────────────


def test_configure_runs_defconfig_with_arch_and_cross_compile(builder, tmp_path, fake_run, monkeypatch):
    monkeypatch.setenv("EBUILD_TEST_SENTINEL", "kept")
    runner = fake_run()
    src = tmp_path / "linux"

    builder.configure(src, defconfig="bcm2711_defconfig", arch="arm64",
                      cross_compile="aarch64-linux-gnu-")

    (cmd, env), = runner.calls
    assert cmd == ["make", "-C", str(src), f"O={builder.kernel_dir}", "bcm2711_defconfig"]
    assert env["ARCH"] == "arm64"
    assert env["CROSS_COMPILE"] == "aarch64-linux-gnu-"
    # The host environment (PATH etc.) must be inherited, not replaced.
    assert env["EBUILD_TEST_SENTINEL"] == "kept"


def test_native_build_does_not_set_cross_compile(builder, tmp_path, fake_run, monkeypatch):
    monkeypatch.delenv("CROSS_COMPILE", raising=False)
    runner = fake_run()

    builder.configure(tmp_path, arch="x86_64")

    (_, env), = runner.calls
    assert env["ARCH"] == "x86_64"
    assert "CROSS_COMPILE" not in env


def test_configure_failure_raises_with_stderr(builder, tmp_path, fake_run):
    fake_run(2)

    with pytest.raises(KernelError, match=r"Kernel configure failed: make: \*\*\* error"):
        builder.configure(tmp_path)


# ── build ───────────────────────────────────────────────────────────


def test_build_defaults_to_image_target_and_returns_output_dir(builder, tmp_path, fake_run):
    runner = fake_run()

    out = builder.build(tmp_path, jobs=8, cross_compile="aarch64-linux-gnu-")

    (cmd, env), = runner.calls
    assert cmd == ["make", "-C", str(tmp_path), f"O={builder.kernel_dir}", "-j8", "Image"]
    assert env["CROSS_COMPILE"] == "aarch64-linux-gnu-"
    assert out == builder.kernel_dir


def test_build_passes_explicit_targets(builder, tmp_path, fake_run):
    runner = fake_run()

    builder.build(tmp_path, arch="arm", targets=["zImage", "dtbs"])

    (cmd, env), = runner.calls
    assert cmd[-2:] == ["zImage", "dtbs"]
    assert "Image" not in cmd
    assert env["ARCH"] == "arm"


def test_build_failure_raises(builder, tmp_path, fake_run):
    fake_run(1)

    with pytest.raises(KernelError, match="Kernel build failed"):
        builder.build(tmp_path)


# ── modules ─────────────────────────────────────────────────────────


def test_build_modules_builds_then_installs(builder, tmp_path, fake_run):
    runner = fake_run()
    src, dest = tmp_path / "linux", tmp_path / "rootfs"

    builder.build_modules(src, dest, jobs=2, cross_compile="aarch64-linux-gnu-")

    cmds = [c for c, _ in runner.calls]
    assert cmds == [
        ["make", "-C", str(src), f"O={builder.kernel_dir}", "-j2", "modules"],
        ["make", "-C", str(src), f"O={builder.kernel_dir}",
         f"INSTALL_MOD_PATH={dest}", "modules_install"],
    ]
    assert all(env["CROSS_COMPILE"] == "aarch64-linux-gnu-" for _, env in runner.calls)


def test_module_build_failure_skips_install(builder, tmp_path, fake_run):
    runner = fake_run(1)

    with pytest.raises(KernelError, match="Module build failed"):
        builder.build_modules(tmp_path, tmp_path / "rootfs")

    assert len(runner.calls) == 1


def test_module_install_failure_raises(builder, tmp_path, fake_run):
    fake_run(0, 1)

    with pytest.raises(KernelError, match="Module install failed"):
        builder.build_modules(tmp_path, tmp_path / "rootfs")


# ── image path ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "arch, rel",
    [
        ("arm64", "arch/arm64/boot/Image"),
        ("arm", "arch/arm/boot/zImage"),
        ("x86_64", "arch/x86/boot/bzImage"),
        ("riscv", "arch/riscv/boot/Image"),
        ("mips", "vmlinux"),
    ],
)
def test_get_image_path_per_arch(builder, arch, rel):
    assert builder.get_image_path(arch) == builder.kernel_dir / rel
