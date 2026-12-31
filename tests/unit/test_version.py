# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild.__version__`` is resolved lazily, and still resolves correctly.

Looking the version up when ``ebuild`` was imported cost every CLI command
the package-metadata scan, even commands that never print a version. These
tests pin both halves: importing the CLI must not resolve it, and every
place that shows it must still show the right value.
"""

import importlib.metadata
import os
import subprocess
import sys
from pathlib import Path

import click
import pytest
from click.testing import CliRunner

import ebuild
import ebuild.cli
from ebuild.cli.commands import cli

REPO_ROOT = Path(__file__).resolve().parents[2]


def _expected_version() -> str:
    try:
        return importlib.metadata.version("embeddedos-ebuild")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def test_importing_the_cli_does_not_resolve_the_version():
    """Fresh interpreter: the import path that every command takes must
    leave ``__version__`` unresolved. A module-level ``from ebuild import
    __version__`` anywhere on that path would resolve it and fail this."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    probe = (
        "import ebuild.cli.commands, ebuild, ebuild.cli; "
        "print('__version__' in vars(ebuild), '__version__' in vars(ebuild.cli))"
    )
    out = subprocess.run(
        [sys.executable, "-c", probe], env=env, cwd=str(REPO_ROOT),
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert out == "False False"


def test_version_matches_distribution_metadata():
    assert ebuild.__version__ == _expected_version()
    assert ebuild.cli.__version__ == ebuild.__version__


def test_version_falls_back_to_unknown_when_not_installed(monkeypatch):
    ebuild.__version__  # cache the real value so teardown restores it
    monkeypatch.delitem(vars(ebuild), "__version__")

    def _missing(_name):
        raise importlib.metadata.PackageNotFoundError(_name)

    monkeypatch.setattr(importlib.metadata, "version", _missing)
    assert ebuild.__version__ == "unknown"


@pytest.mark.parametrize("module", [ebuild, ebuild.cli])
def test_other_missing_attributes_still_raise(module):
    with pytest.raises(AttributeError, match="no_such_attribute"):
        module.no_such_attribute


def test_version_flag_prints_the_version():
    result = CliRunner().invoke(cli, ["--version"])
    assert result.exit_code == 0, result.output
    assert result.output == f"ebuild, version {ebuild.__version__}\n"


def test_version_flag_is_listed_in_help():
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0, result.output
    assert "--version" in result.output
    assert "Show the version and exit." in result.output


def test_package_deliverable_defaults_to_the_ebuild_version():
    command = cli.commands["package-deliverable"]
    param = next(p for p in command.params if p.name == "version")
    with click.Context(command) as ctx:
        assert param.get_default(ctx) == ebuild.__version__
