# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The "next steps" printed by ``new`` and ``init`` must lead to the project."""

from pathlib import Path

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli

COMMANDS = {
    "new": ["new", "proj", "--template", "rtos-app", "--board", "stm32f4"],
    "init": ["init", "proj", "--template", "rtos", "--target", "stm32f4"],
}


def cd_targets(output):
    """Every directory the output tells the developer to cd into."""
    return [
        line.split("cd ", 1)[1].split(" && ")[0].strip()
        for line in output.splitlines() if "cd " in line
    ]


@pytest.mark.parametrize("command, expected", [("new", 1), ("init", 2)])
def test_cd_hint_includes_the_output_dir(tmp_path, monkeypatch, command, expected):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(cli, [*COMMANDS[command], "--output-dir", "work/apps"])

    assert result.exit_code == 0, (result.output, result.exception)
    targets = cd_targets(result.output)
    assert len(targets) == expected, result.output
    for target in targets:
        assert (Path(target) / "build.yaml").is_file(), target


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_cd_hint_is_just_the_name_without_an_output_dir(tmp_path, monkeypatch, command):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(cli, COMMANDS[command])

    assert result.exit_code == 0, (result.output, result.exception)
    assert set(cd_targets(result.output)) == {"proj"}
