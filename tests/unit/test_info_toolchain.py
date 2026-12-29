# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild info` shows the toolchain the build will use.

It printed the raw `compiler` and `arch` fields and ignored `target:`, the
key every `ebuild new` template writes. A scaffolded nrf52 project, which
builds with arm-none-eabi-gcc, was reported as "Compiler: gcc (arch:
x86_64)".
"""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli

pytestmark = pytest.mark.ebuild

_BUILD_YAML = """\
project:
  name: blink
  version: 0.1.0
toolchain:
  target: {target}
targets:
  - name: blink
    type: executable
    sources: [src/main.c]
"""


def _info(tmp_path, monkeypatch, target):
    (tmp_path / "build.yaml").write_text(_BUILD_YAML.format(target=target),
                                         encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return CliRunner().invoke(cli, ["info"])


def test_a_cross_target_is_reported_as_that_toolchain(tmp_path, monkeypatch):
    monkeypatch.setattr("ebuild.build.toolchain.shutil.which",
                        lambda name: "/opt/arm/bin/" + name)
    result = _info(tmp_path, monkeypatch, "arm-none-eabi")
    assert result.exit_code == 0, result.output
    assert "Target  : arm-none-eabi" in result.output
    assert "Compiler: arm-none-eabi-gcc (arch: arm)" in result.output
    assert "x86_64" not in result.output


def test_an_uninstalled_target_is_named_not_hidden(tmp_path, monkeypatch):
    monkeypatch.setattr("ebuild.build.toolchain.shutil.which", lambda name: None)
    result = _info(tmp_path, monkeypatch, "arm-none-eabi")
    assert result.exit_code == 0, result.output
    assert "Target  : arm-none-eabi" in result.output
    assert "not found on PATH" in result.output
    assert "x86_64" not in result.output
