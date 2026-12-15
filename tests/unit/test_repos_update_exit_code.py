# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild repos update` must exit non-zero when a pull fails.

DepsManager.update() reports a failed `git pull --ff-only` as the string
"failed: <git stderr>". The command printed it as an error and then exited 0,
so a script or CI job running `ebuild repos update` could not tell that its
cached eos/eboot checkouts were left stale.
"""

import os
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

import ebuild.deps.manager as manager
from ebuild.cli.commands import cli


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Keep DepsManager off the real ~/.ebuild."""
    monkeypatch.setattr(manager, "EBUILD_CONFIG_PATH", tmp_path / "config.yaml")
    monkeypatch.setattr(manager, "ensure_ebuild_home", lambda: tmp_path)
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(tmp_path / "repos"))
    return tmp_path


def _update_returning(monkeypatch, results):
    monkeypatch.setattr(manager.DepsManager, "update",
                        lambda self, repo_name=None: dict(results))
    return CliRunner().invoke(cli, ["repos", "update"])


def test_a_failed_pull_fails_the_command_after_reporting_every_repo(monkeypatch):
    result = _update_returning(monkeypatch, {
        "eos": "failed: fatal: Not possible to fast-forward, aborting.",
        "eboot": "updated",
    })
    assert "eos: failed: fatal: Not possible to fast-forward" in result.output
    assert "eboot: updated" in result.output
    assert result.exit_code == 1


@pytest.mark.parametrize("results", [
    {"eos": "updated", "eboot": "updated"},
    {"eos": "updated", "eboot": "linked (skipped)"},
    {"eos": "not cloned", "eboot": "not cloned"},
], ids=["all-updated", "linked", "not-cloned"])
def test_no_failure_exits_zero(monkeypatch, results):
    result = _update_returning(monkeypatch, results)
    assert result.exit_code == 0, result.output


def test_a_real_failed_git_pull_exits_non_zero(isolated_home, monkeypatch):
    """End to end through DepsManager: a clone with no upstream cannot pull."""
    # Ignore the host's git configuration so the result does not depend on it.
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = Path(isolated_home) / "repos" / "eos"
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)

    result = CliRunner().invoke(cli, ["repos", "update", "eos"])

    assert "eos: failed:" in result.output
    assert result.exit_code == 1
