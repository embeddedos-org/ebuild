# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Output of the commands that turn a hardware description into configs.

``analyze`` and ``generate-board`` run the same steps and differ in the first
message and in what they print about each peripheral.
"""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli

HARDWARE = "STM32F4 with SPI and UART"


def run(monkeypatch, tmp_path, *args):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(cli, list(args))
    assert result.exit_code == 0, (result.output, result.exception)
    return [line.strip() for line in result.output.splitlines() if line.strip()]


def index_of(lines, start):
    (index,) = [i for i, line in enumerate(lines) if line.startswith(start)]
    return index


CASES = {
    "analyze": (["analyze", HARDWARE, "--output-dir", "out"], "Generating configs..."),
    "generate-board": (["generate-board", "--describe", HARDWARE, "--output", "out"],
                       "Generating board/boot/build configs..."),
}


@pytest.mark.parametrize("command", sorted(CASES))
def test_steps_run_and_report_in_order(monkeypatch, tmp_path, command):
    args, first_step = CASES[command]
    lines = run(monkeypatch, tmp_path, *args)

    summary = index_of(lines, "[info] MCU: STM32F4 (")
    assert lines[summary + 1] == "[info] Arch: arm"
    assert lines[summary + 2] == "[info] Peripherals: 2 detected"

    order = [summary] + [index_of(lines, text) for text in (
        first_step, "[ok]   board: ", "[ok]   boot: ", "Validating generated configs...",
        "Generating eboot integration files...", "[ok]   linker_fragment: ",
    )]
    assert order == sorted(order), lines


@pytest.mark.parametrize("command", sorted(CASES))
def test_every_listed_file_exists(monkeypatch, tmp_path, command):
    lines = run(monkeypatch, tmp_path, *CASES[command][0])
    listed = [line.split(": ", 1)[1] for line in lines
              if line.startswith("[ok]   ") and ": " in line]
    assert len(listed) >= 6
    for path in listed:
        assert (tmp_path / path).is_file(), path
