# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild test --filter`` with a runner that cannot filter must say so."""

import subprocess

import pytest
from click.testing import CliRunner

from ebuild.cli import commands
from ebuild.cli.commands import cli


@pytest.mark.parametrize("args, warned", [
    (["--runner", "make", "--filter", "uart"], True),
    (["--runner", "make"], False),
    (["--runner", "pytest", "--filter", "uart"], False),
])
def test_ignored_filter_is_announced(tmp_path, monkeypatch, args, warned):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        commands.subprocess, "run",
        lambda argv, **_kwargs: subprocess.CompletedProcess(argv, 0, "", ""))

    result = CliRunner().invoke(cli, ["test", *args])

    assert result.exit_code == 0, (result.output, result.exception)
    assert ("--filter 'uart' has no effect" in result.output) is warned
