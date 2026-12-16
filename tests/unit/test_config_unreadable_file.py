# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A --config that exists but cannot be read as text is an error message."""

from click.testing import CliRunner

from ebuild.cli.commands import cli


def info(path):
    result = CliRunner().invoke(cli, ["info", "--config", str(path)])
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    return result.output


def test_file_in_another_encoding(tmp_path):
    path = tmp_path / "build.yaml"
    path.write_bytes("name: caf\u00e9\n".encode("latin-1"))
    assert "build.yaml is not valid UTF-8 (byte 9)" in info(path)


def test_directory_instead_of_a_file(tmp_path):
    assert "is a directory, not a config file" in info(tmp_path)
