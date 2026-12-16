# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild test`` builds the project first, so it meets every package error ``build`` does."""

import pytest
from click.testing import CliRunner

from ebuild.cli import commands
from ebuild.cli.commands import cli
from ebuild.packages.builder import BuildError
from ebuild.packages.fetcher import FetchError

BUILD_YAML = """name: app
packages:
  - name: no-such-package
targets:
  - {name: unit, type: test, sources: [t.c]}
"""


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "recipes").mkdir()
    (tmp_path / "build.yaml").write_text(BUILD_YAML, encoding="utf-8")
    (tmp_path / "t.c").write_text("int main(void){return 0;}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(commands, "_workspace_repo_paths", dict)
    # These tests are about packages; they must not need a host compiler.
    monkeypatch.setattr(commands, "resolve_toolchain", lambda _toolchain: None)
    return tmp_path


def test_unresolvable_package_is_reported(project):
    result = CliRunner().invoke(cli, ["test"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Package error: " in result.output
    assert "no-such-package" in result.output


@pytest.mark.parametrize("error", [FetchError, BuildError])
def test_package_that_does_not_fetch_or_build_is_reported(project, monkeypatch, error):
    def fail(*_args, **_kwargs):
        raise error("zlib: connection refused")

    monkeypatch.setattr(commands, "_install_packages", fail)

    result = CliRunner().invoke(cli, ["test"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Package error: zlib: connection refused" in result.output
