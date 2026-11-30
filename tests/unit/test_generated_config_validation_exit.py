# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""analyze and generate-board must fail when their generated configs do.

Both printed "Validation: FAIL ... arch: Architecture is required" and then
"[ok] ... complete" with exit code 0, so a script or CI job accepted a
board.yaml with no architecture. generate-project already exits 1 here.
"""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli


@pytest.mark.parametrize("args", [
    ["analyze", "hello", "--output-dir", "out"],
    ["generate-board", "--describe", "hello", "--output", "out"],
])
def test_invalid_generated_config_exits_non_zero(tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(cli, args)
    assert "Validation: FAIL" in result.output
    assert result.exit_code == 1
    assert "complete" not in result.output.lower().split("validation: fail")[-1]


@pytest.mark.parametrize("args", [
    ["analyze", "STM32F407 board with UART, SPI and I2C", "--output-dir", "out"],
    ["generate-board", "--mcu", "stm32f407", "--output", "out"],
])
def test_valid_generated_config_still_succeeds(tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(cli, args)
    assert "Validation: PASS" in result.output
    assert result.exit_code == 0, result.output
