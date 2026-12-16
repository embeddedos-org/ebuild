# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A misspelt ``backend:`` in build.yaml is the same clean error from every command."""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli


@pytest.mark.parametrize("command", ["configure", "build"])
def test_unknown_backend_is_reported(tmp_path, monkeypatch, command):
    (tmp_path / "build.yaml").write_text(
        "name: app\nbackend: cmaek\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, [command])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Unknown build backend 'cmaek'" in result.output
