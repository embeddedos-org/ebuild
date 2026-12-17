# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests for ebuild.firmware.firmware.FirmwareBuilder.

Unit tests replace ``subprocess.run`` — the process boundary — with a
recorder, so they check the exact commands each RTOS backend issues and how
non-zero exits are reported. Integration tests at the bottom drive a real
CMake + host compiler when both are installed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import ebuild.firmware.firmware as fw
from ebuild.firmware.firmware import FirmwareBuilder, FirmwareError
from tests.support import gcc_is_missing


class _FakeRun:
    """Records commands; returns the queued exit codes, then 0."""

    def __init__(self, *codes):
        self.codes = list(codes)
        self.cmds = []

    def __call__(self, cmd, **kwargs):
        self.cmds.append(list(cmd))
        code = self.codes.pop(0) if self.codes else 0
        return SimpleNamespace(returncode=code, stderr=b"compiler said no")


@pytest.fixture
def fake_run(monkeypatch):
    def install(*codes):
        runner = _FakeRun(*codes)
        monkeypatch.setattr(fw.subprocess, "run", runner)
        return runner

    return install


class _Log:
    def __init__(self):
        self.steps = []

    def step(self, msg):
        self.steps.append(msg)


def test_constructor_creates_firmware_dir(tmp_path):
    builder = FirmwareBuilder(tmp_path / "out" / "nested")

    assert builder.firmware_dir == tmp_path / "out" / "nested" / "firmware"
    assert builder.firmware_dir.is_dir()


def test_unsupported_rtos_is_rejected_before_running_anything(tmp_path, fake_run):
    runner = fake_run()

    with pytest.raises(FirmwareError, match="Unsupported RTOS 'threadx'") as exc:
        FirmwareBuilder(tmp_path).build(tmp_path, rtos="threadx")

    for name in FirmwareBuilder.SUPPORTED_RTOS:
        assert name in str(exc.value)
    assert runner.cmds == []


def test_build_logs_a_step_when_logger_given(tmp_path, fake_run):
    fake_run()
    log = _Log()

    FirmwareBuilder(tmp_path, log=log).build(tmp_path, rtos="nuttx", board="sim")

    assert log.steps == ["Building firmware: rtos=nuttx, board=sim"]


# ── zephyr ──────────────────────────────────────────────────────────


def test_zephyr_invokes_west_with_board_and_extra_defines(tmp_path, fake_run):
    runner = fake_run()
    builder = FirmwareBuilder(tmp_path / "b")
    src = tmp_path / "app"

    out = builder.build(
        src, rtos="zephyr", board="nrf52840dk", extra_args={"CONF_FILE": "prj.conf", "X": "1"}
    )

    out_dir = builder.firmware_dir / "zephyr"
    assert runner.cmds == [
        ["west", "build", "-b", "nrf52840dk", str(src), "-d", str(out_dir),
         "-DCONF_FILE=prj.conf", "-DX=1"]
    ]
    assert out == out_dir / "zephyr" / "zephyr.bin"
    assert out_dir.is_dir()


def test_zephyr_failure_reports_stderr(tmp_path, fake_run):
    fake_run(1)

    with pytest.raises(FirmwareError, match="Zephyr build failed: compiler said no"):
        FirmwareBuilder(tmp_path).build(tmp_path, rtos="zephyr")


# ── freertos ────────────────────────────────────────────────────────


def test_freertos_configures_then_builds_with_toolchain_prefix(tmp_path, fake_run):
    runner = fake_run()
    builder = FirmwareBuilder(tmp_path / "b")
    src = tmp_path / "src"

    out = builder.build(src, rtos="freertos", board="stm32f4", toolchain="arm-none-eabi-")

    out_dir = builder.firmware_dir / "freertos"
    assert runner.cmds == [
        ["cmake", "-B", str(out_dir), "-S", str(src),
         "-DCMAKE_C_COMPILER=arm-none-eabi-gcc", "-DBOARD=stm32f4",
         "-DCMAKE_SYSTEM_NAME=Generic",
         "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY"],
        ["cmake", "--build", str(out_dir)],
    ]
    assert out == out_dir


@pytest.mark.parametrize(
    "codes, message, n_cmds",
    [((1,), "FreeRTOS cmake failed", 1), ((0, 2), "FreeRTOS build failed", 2)],
)
def test_freertos_stops_at_first_failing_step(tmp_path, fake_run, codes, message, n_cmds):
    runner = fake_run(*codes)

    with pytest.raises(FirmwareError, match=message):
        FirmwareBuilder(tmp_path).build(tmp_path, rtos="freertos")

    assert len(runner.cmds) == n_cmds


# ── nuttx ───────────────────────────────────────────────────────────


def test_nuttx_runs_make_with_board_and_crossdev(tmp_path, fake_run):
    runner = fake_run()
    builder = FirmwareBuilder(tmp_path / "b")
    src = tmp_path / "nuttx"

    out = builder.build(src, rtos="nuttx", board="sim:nsh", toolchain="riscv64-unknown-elf-")

    out_dir = builder.firmware_dir / "nuttx"
    assert runner.cmds == [
        ["make", "-C", str(src), "BOARD=sim:nsh",
         "CROSSDEV=riscv64-unknown-elf-", f"O={out_dir}"]
    ]
    assert out == out_dir / "nuttx.bin"


def test_nuttx_failure_raises(tmp_path, fake_run):
    fake_run(2)

    with pytest.raises(FirmwareError, match="NuttX build failed"):
        FirmwareBuilder(tmp_path).build(tmp_path, rtos="nuttx")


# ── generic ─────────────────────────────────────────────────────────


def test_generic_is_the_default_and_builds_release(tmp_path, fake_run):
    runner = fake_run()
    builder = FirmwareBuilder(tmp_path / "b")
    src = tmp_path / "src"

    out = builder.build(src)

    out_dir = builder.firmware_dir / "generic"
    assert runner.cmds == [
        ["cmake", "-B", str(out_dir), "-S", str(src),
         "-DCMAKE_C_COMPILER=arm-none-eabi-gcc", "-DCMAKE_BUILD_TYPE=Release",
         "-DCMAKE_SYSTEM_NAME=Generic",
         "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY"],
        ["cmake", "--build", str(out_dir)],
    ]
    assert out == out_dir


@pytest.mark.parametrize(
    "codes, message", [((1,), "Generic cmake failed"), ((0, 1), "Generic build failed")]
)
def test_generic_failures_raise(tmp_path, fake_run, codes, message):
    fake_run(*codes)

    with pytest.raises(FirmwareError, match=message):
        FirmwareBuilder(tmp_path).build(tmp_path)


# ── integration: real CMake ─────────────────────────────────────────

_no_cmake = shutil.which("cmake") is None


@pytest.mark.skipif(_no_cmake, reason="cmake not installed")
def test_generic_build_with_real_cmake_reports_missing_cmakelists(tmp_path):
    empty_src = tmp_path / "src"
    empty_src.mkdir()

    with pytest.raises(FirmwareError, match="Generic cmake failed"):
        FirmwareBuilder(tmp_path / "b").build(empty_src, toolchain="")


def _cmake_can_build_c(tmp_path: Path) -> bool:
    """True when the default CMake generator can drive gcc on this host."""
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.10)\nproject(p C)\n", encoding="utf-8"
    )
    result = subprocess.run(
        ["cmake", "-S", str(probe), "-B", str(probe / "b"), "-DCMAKE_C_COMPILER=gcc"],
        capture_output=True,
    )
    return result.returncode == 0


@pytest.mark.skipif(_no_cmake or gcc_is_missing(), reason="cmake or gcc not installed")
def test_generic_build_with_real_cmake_produces_a_library(tmp_path):
    if not _cmake_can_build_c(tmp_path):
        pytest.skip("default CMake generator cannot build C on this host")

    src = tmp_path / "src"
    src.mkdir()
    (src / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.10)\n"
        "project(fw C)\n"
        "add_library(fw STATIC fw.c)\n",
        encoding="utf-8",
    )
    (src / "fw.c").write_text("int fw_answer(void) { return 42; }\n", encoding="utf-8")

    out = FirmwareBuilder(tmp_path / "b").build(src, toolchain="")

    libs = list(out.rglob("*fw.a")) + list(out.rglob("fw.lib"))
    assert libs, sorted(p.name for p in out.rglob("*"))
