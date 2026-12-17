# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""build_sim_image() compiles its sources concurrently, with the old results.

The objects, the link line and the reported compile error are the same as
when the sources were compiled one after another.
"""

import subprocess
import threading
import time
from pathlib import Path

import pytest

from ebuild.cli import golden_path
from ebuild.cli.logger import Logger

SPEC = {
    "cflags": ["-Os"],
    "includes": ["kernel/include"],
    "ldflags": ["-mthumb"],
    "linker_script": "boards/x.ld",
    "libs": ["-lc"],
    "sources": ["kernel/src/task.c", "kernel/src/sync.c", "boards/startup.S"],
}


class _FakeCompiler:
    def __init__(self, failing=(), delay=0.0):
        self.failing = set(failing)
        self.delay = delay
        self.calls = []
        self.lock = threading.Lock()
        self.active = 0
        self.peak = 0

    def __call__(self, cmd, capture_output=True, text=True):
        with self.lock:
            self.calls.append(cmd)
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            time.sleep(self.delay)
            if "-c" in cmd:
                src = Path(cmd[cmd.index("-c") + 1]).name
                if src in self.failing:
                    return subprocess.CompletedProcess(cmd, 1, "", f"{src}: error\n")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        finally:
            with self.lock:
                self.active -= 1


def _build(tmp_path, monkeypatch, compiler):
    monkeypatch.setattr(golden_path.subprocess, "run", compiler)
    app = {"sources": [tmp_path / "app" / "main.c"], "includes": [tmp_path / "app"]}
    return golden_path.build_sim_image(
        tmp_path / "eos", SPEC, app, tmp_path / "out", "arm-none-eabi-gcc", Logger()
    )


def test_objects_and_link_line_keep_source_order(tmp_path, monkeypatch):
    compiler = _FakeCompiler(delay=0.01)
    elf = _build(tmp_path, monkeypatch, compiler)

    obj_dir = tmp_path / "out" / "obj"
    expected_objects = [
        str(obj_dir / "00_task.c.o"),
        str(obj_dir / "01_sync.c.o"),
        str(obj_dir / "02_startup.S.o"),
        str(obj_dir / "03_main.c.o"),
    ]
    compiles = [c for c in compiler.calls if "-c" in c]
    assert sorted(c[-1] for c in compiles) == sorted(expected_objects)
    link = compiler.calls[-1]
    assert "-c" not in link
    assert link == [
        "arm-none-eabi-gcc", "-mthumb", "-T", str(tmp_path / "eos" / "boards/x.ld"),
        *expected_objects, "-lc", "-o", str(elf),
    ]


def test_first_failing_source_is_the_one_reported(tmp_path, monkeypatch):
    compiler = _FakeCompiler(failing={"sync.c", "main.c"})
    with pytest.raises(golden_path.SimError) as excinfo:
        _build(tmp_path, monkeypatch, compiler)
    assert "compiling " in str(excinfo.value)
    assert str(tmp_path / "eos" / "kernel/src/sync.c") in str(excinfo.value)
    assert "sync.c: error" in str(excinfo.value)
    # Nothing is linked after a failed compile.
    assert all("-c" in c for c in compiler.calls)


def test_sources_compile_concurrently(tmp_path, monkeypatch):
    if (golden_path.os.cpu_count() or 1) < 2:
        pytest.skip("needs more than one CPU")
    compiler = _FakeCompiler(delay=0.2)
    _build(tmp_path, monkeypatch, compiler)
    assert compiler.peak > 1
