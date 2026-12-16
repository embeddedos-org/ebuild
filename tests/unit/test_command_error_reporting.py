# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The wording and exit status of each failure the project commands expect."""

import subprocess

import pytest
from click.testing import CliRunner

from ebuild.build.toolchain import ToolchainError
from ebuild.cli import commands
from ebuild.cli.commands import cli
from ebuild.core.config import ConfigError
from ebuild.core.graph import CycleError
from ebuild.packages.builder import BuildError
from ebuild.packages.fetcher import FetchError
from ebuild.packages.recipe import RecipeError
from ebuild.packages.resolver import ResolveError

MISSING = FileNotFoundError(2, "No such file or directory", "cc")
FAILED = subprocess.CalledProcessError(2, ["cmake", "-B", "out"])

TOOL_MESSAGES = [
    (MISSING, "Required tool or file not found: cc"),
    (FAILED, "Command failed (exit code 2): cmake -B out"),
    (ToolchainError("boom"), "Toolchain error: boom"),
]
CONFIG_MESSAGES = [
    (ConfigError("boom"), "Configuration error: boom"),
    (RecipeError("boom"), "Configuration error: boom"),
]
PACKAGE_MESSAGES = [
    (kind("boom"), "Package error: boom")
    for kind in (ResolveError, FetchError, BuildError)
]

REPORTED = {
    "build": [
        *TOOL_MESSAGES, *CONFIG_MESSAGES, *PACKAGE_MESSAGES,
        (CycleError("boom"), "Dependency error: boom"),
        (RuntimeError("boom"), "boom"),
    ],
    "configure": [
        *TOOL_MESSAGES, *CONFIG_MESSAGES,
        *[(kind("boom"), "Error: boom")
          for kind in (CycleError, ResolveError, FetchError, BuildError)],
    ],
    "info": [
        (MISSING, str(MISSING)),
        (ConfigError("boom"), "Configuration error: boom"),
        (CycleError("boom"), "Dependency error: boom"),
    ],
    "install": [(MISSING, str(MISSING)), *CONFIG_MESSAGES, *PACKAGE_MESSAGES],
}


def run_failing(monkeypatch, command, error):
    def fail(_path):
        raise error

    monkeypatch.setattr(commands, "load_config", fail)
    return CliRunner().invoke(cli, [command])


@pytest.mark.parametrize(
    "command, error, message",
    [(c, e, m) for c, cases in REPORTED.items() for e, m in cases],
)
def test_expected_failure_is_one_line_and_exit_1(monkeypatch, command, error, message):
    result = run_failing(monkeypatch, command, error)

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert f"[error] {message}\n" in result.output
    assert result.output.count("[error]") == 1


@pytest.mark.parametrize("command", sorted(REPORTED))
def test_unexpected_failure_is_not_hidden(monkeypatch, command):
    result = run_failing(monkeypatch, command, KeyError("bug"))
    assert isinstance(result.exception, KeyError)
