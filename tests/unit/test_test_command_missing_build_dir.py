# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild test --runner ctest`` before the project has been built."""

import sys
from pathlib import Path

from click.testing import CliRunner

from ebuild.cli import commands
from ebuild.cli.commands import cli


def test_missing_build_dir_is_not_reported_as_a_missing_runner(tmp_path, monkeypatch):
    # sys.executable stands in for ctest, so that the program certainly exists
    # and the working directory is the only thing missing.
    monkeypatch.setattr(
        commands, "_runner_argv",
        lambda runner, source_dir, build_dir, name_filter: (
            runner, [sys.executable, "-c", "pass"], build_dir),
    )
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["test", "--runner", "ctest", "--build-dir", "out"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert f"ctest runs in {Path('out')}, which does not exist" in result.output
    assert "not installed" not in result.output
