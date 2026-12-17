# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild build` must measure a cross image with the toolchain's own `size`.

`_report_footprint` chose the size tool from ``toolchain.target`` alone. A
build.yaml that names its cross toolchain with ``prefix:`` (every shipped
example does) or with ``compiler: arm-none-eabi-gcc`` has no ``target``, so
the footprint of an ARM image was taken with the host `size`.
"""

from types import SimpleNamespace

import pytest

from ebuild.build.footprint import Footprint
from ebuild.cli import commands
from ebuild.core.config import ProjectConfig, TargetConfig, ToolchainConfig


def _fake_size_path(prefix):
    return f"/opt/fake/bin/{prefix}-size"


def _size_tool_asked_for(tmp_path, monkeypatch, toolchain):
    """Return the prefixes asked for and the size tools `measure` was given."""
    monkeypatch.chdir(tmp_path)
    asked = []
    used = []

    def fake_find_size_tool(prefix=None):
        asked.append(prefix)
        return _fake_size_path(prefix)

    def fake_measure(artifact, tool=None):
        used.append(tool)
        return Footprint(text=1000, data=200, bss=500)

    monkeypatch.setattr("ebuild.build.footprint.find_size_tool", fake_find_size_tool)
    monkeypatch.setattr("ebuild.build.footprint.measure", fake_measure)
    monkeypatch.setattr(commands, "executable_output_path",
                        lambda build_dir, name: build_dir / name)

    cfg = ProjectConfig(
        name="app", version="1", source_dir=tmp_path, toolchain=toolchain,
        targets=[TargetConfig(name="app", target_type="executable",
                              sources=["a.c"])],
    )
    build = tmp_path / "_build"
    build.mkdir()
    (build / "app").write_bytes(b"\x7fELF")
    log = SimpleNamespace(info=lambda *a, **k: None, debug=lambda *a, **k: None,
                          warning=lambda *a, **k: None)

    commands._report_footprint(cfg, build, log)
    return asked, used


@pytest.mark.parametrize("toolchain", [
    ToolchainConfig(compiler="gcc", arch="arm", prefix="arm-none-eabi-"),
    ToolchainConfig(compiler="arm-none-eabi-gcc", arch="arm"),
], ids=["prefix", "prefixed-compiler"])
def test_cross_toolchain_without_target_uses_its_own_size(
        tmp_path, monkeypatch, toolchain):
    asked, used = _size_tool_asked_for(tmp_path, monkeypatch, toolchain)
    assert asked == ["arm-none-eabi"]
    assert used == [_fake_size_path("arm-none-eabi")]


def test_host_toolchain_still_uses_the_host_size(tmp_path, monkeypatch):
    toolchain = ToolchainConfig(compiler="gcc")
    asked, used = _size_tool_asked_for(tmp_path, monkeypatch, toolchain)
    assert asked == ["host"]
    assert used == [_fake_size_path("host")]
