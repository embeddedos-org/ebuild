# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild test`` echoes what a runner printed even when some of it is not text."""

import sys

import pytest
from click.testing import CliRunner

from ebuild.cli import commands
from ebuild.cli.commands import cli

# 0x81 is undefined in cp1252 and is not a valid start byte in UTF-8.
# The program goes in a file: the command echoes its argv, which would otherwise
# contain the expected text whatever happened to the output.
SCRIPT = (
    "import sys; "
    "sys.stdout.buffer.write(b'before \\x81 after\\n'); "
    "sys.exit({code})"
)


@pytest.mark.parametrize("code", [0, 3])
def test_output_with_an_undecodable_byte_is_shown(tmp_path, monkeypatch, code):
    runner_file = tmp_path / "runner.py"
    runner_file.write_text(SCRIPT.format(code=code), encoding="utf-8")
    monkeypatch.setattr(
        commands, "_runner_argv",
        lambda runner, source_dir, build_dir, name_filter: (
            "make test", [sys.executable, str(runner_file)], source_dir),
    )
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["test", "--runner", "make"])

    assert result.exit_code == code, (result.output, result.exception)
    assert "before \\x81 after" in result.output
