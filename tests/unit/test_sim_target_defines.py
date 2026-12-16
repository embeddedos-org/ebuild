# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild sim`` compiles the application with the defines build.yaml gives it."""

import subprocess
from pathlib import Path

from ebuild.cli import golden_path
from ebuild.cli.logger import Logger

BUILD_YAML = """targets:
  - name: app
    type: executable
    sources: [main.c]
    defines: [BLINK_MS=250, USE_LED]
"""

SPEC = {
    "sources": ["kernel.c"],
    "includes": ["include"],
    "cflags": ["-mcpu=cortex-m3"],
    "ldflags": [],
    "linker_script": "sim.ld",
}


def compile_commands(tmp_path: Path, monkeypatch, build_yaml: str):
    """The argv of each compile step, keyed by source file name."""
    (tmp_path / "main.c").write_text("int main(void){return 0;}", encoding="utf-8")
    (tmp_path / "build.yaml").write_text(build_yaml, encoding="utf-8")
    commands = []

    def record(cmd, **_kwargs):
        commands.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(golden_path.subprocess, "run", record)
    app = golden_path._application(tmp_path, "build.yaml")
    golden_path.build_sim_image(
        tmp_path / "eos", SPEC, app, tmp_path / "out", "cc", Logger())
    return {Path(c[c.index("-c") + 1]).name: c for c in commands if "-c" in c}


def test_defines_reach_the_application_source(tmp_path, monkeypatch):
    commands = compile_commands(tmp_path, monkeypatch, BUILD_YAML)
    assert "-DBLINK_MS=250" in commands["main.c"]
    assert "-DUSE_LED" in commands["main.c"]


def test_defines_do_not_reach_the_kernel(tmp_path, monkeypatch):
    commands = compile_commands(tmp_path, monkeypatch, BUILD_YAML)
    assert not [a for a in commands["kernel.c"] if a.startswith("-D")]


def test_a_target_without_defines_gets_none(tmp_path, monkeypatch):
    build_yaml = BUILD_YAML.replace("    defines: [BLINK_MS=250, USE_LED]\n", "")
    commands = compile_commands(tmp_path, monkeypatch, build_yaml)
    assert not [a for a in commands["main.c"] if a.startswith("-D")]
