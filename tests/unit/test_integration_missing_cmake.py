# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``integration`` and ``qemu`` on a machine without CMake."""

import pytest
from click.testing import CliRunner

from ebuild.cli import integration
from ebuild.cli.commands import cli


@pytest.mark.parametrize("command", ["integration", "qemu"])
def test_missing_cmake_is_reported(tmp_path, monkeypatch, command):
    repo = tmp_path / "eos"
    repo.mkdir()
    (repo / "CMakeLists.txt").write_text("project(eos C)\n", encoding="utf-8")
    monkeypatch.setattr(integration, "_find_repos", lambda _workspace: {"eos": repo})

    def no_such_program(cmd, **_kwargs):
        raise FileNotFoundError(2, "No such file or directory", cmd[0])

    monkeypatch.setattr(integration.subprocess, "run", no_such_program)

    result = CliRunner().invoke(cli, [
        command, "--workspace", str(tmp_path), "--build-dir", str(tmp_path / "out"),
    ])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert "cmake not found on PATH" in result.output
    assert not (tmp_path / "out" / "initramfs.cpio.gz").exists()
