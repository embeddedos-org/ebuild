# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild test` with a native test binary the host cannot execute.

A test target built with a cross toolchain (an ``rtos-app`` project for
``stm32f4``, say) is an Arm ELF. Running it raised OSError -- ENOEXEC on
Linux, WinError 193 on Windows -- straight out of ``_run_native_tests``,
so the user got a traceback and the remaining targets never ran.
"""
import errno
from types import SimpleNamespace

import pytest

from ebuild.build.layout import executable_output_path
from ebuild.cli import commands
from ebuild.core.config import ProjectConfig, TargetConfig


class _RecordingLog:
    def __init__(self):
        self.errors = []
        self.successes = []

    def error(self, msg):
        self.errors.append(msg)

    def success(self, msg):
        self.successes.append(msg)

    def step(self, msg):
        pass

    info = warning = debug = step


def test_unrunnable_binary_is_a_reported_failure(tmp_path, monkeypatch):
    cfg = ProjectConfig(
        name="p", version="1", source_dir=tmp_path,
        targets=[TargetConfig(name="t_cross", target_type="test", sources=["a.c"]),
                 TargetConfig(name="t_host", target_type="test", sources=["b.c"])],
    )
    build = tmp_path / "b"
    build.mkdir()
    cross = executable_output_path(build, "t_cross")
    host = executable_output_path(build, "t_host")
    cross.write_bytes(b"\x7fELF")
    host.write_bytes(b"")

    monkeypatch.setattr(commands, "_configure_ninja_backend", lambda *a, **k: None)
    ran = []

    def fake_run(argv, *a, **k):
        if argv[0] == str(cross):
            raise OSError(errno.ENOEXEC, "Exec format error", str(cross))
        ran.append(argv[0])
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(commands.subprocess, "run", fake_run)
    log = _RecordingLog()

    with pytest.raises(SystemExit) as exc:
        commands._run_native_tests(cfg, list(cfg.targets), build, log, None)

    assert exc.value.code == 1
    assert str(host) in ran, "the remaining targets must still run"
    assert any("t_cross" in e and "cannot be run" in e for e in log.errors), log.errors
    assert any("1 of 2 test targets failed" in e for e in log.errors), log.errors
