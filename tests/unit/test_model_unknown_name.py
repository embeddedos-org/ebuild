# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Every command that takes a registered model's name rejects an unknown one alike."""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli


@pytest.mark.parametrize("command", ["pin", "verify", "show"])
def test_unknown_name_is_one_error_and_exit_1(tmp_path, monkeypatch, command):
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["model", command, "--name", "nope"])

    assert result.exit_code == 1
    assert result.output == "[error] Model 'nope' is not registered.\n"
