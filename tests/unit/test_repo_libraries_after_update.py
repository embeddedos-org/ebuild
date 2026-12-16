# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Cached eos/eboot libraries must not outlive the sources they were built from."""

import shutil
import subprocess

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import _cached_repo_libraries, cli
from ebuild.deps.manager import DepsManager

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=str(cwd), check=True, capture_output=True,
    )


@pytest.fixture
def clone(tmp_path, monkeypatch):
    """A cached eos clone with built archives, one commit behind its origin."""
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-q", "-b", "master")
    (origin / "CMakeLists.txt").write_text("project(eos C)\n", encoding="utf-8")
    git(origin, "add", ".")
    git(origin, "commit", "-q", "-m", "one")
    git(origin, "branch", "v2")

    repos = tmp_path / "repos"
    repos.mkdir()
    git(repos, "clone", "-q", str(origin), "eos")
    (repos / "eos" / "_ebuild" / "core").mkdir(parents=True)
    (repos / "eos" / "_ebuild" / "core" / "libeos.a").write_bytes(b"!<arch>\n")
    (repos / "eos" / "_ebuild" / "core" / "task.o").write_bytes(b"obj")

    git(origin, "commit", "-q", "--allow-empty", "-m", "two")

    monkeypatch.setenv("EBUILD_REPOS_DIR", str(repos))
    monkeypatch.setattr(DepsManager, "load_config", lambda self: {"repos": {}})
    monkeypatch.setattr(DepsManager, "save_config", lambda self: None)
    return repos / "eos"


def test_update_expires_the_archives_but_keeps_the_objects(clone):
    assert _cached_repo_libraries(clone)[1] == ["eos"]

    result = CliRunner().invoke(cli, ["repos", "update", "eos"])

    assert result.exit_code == 0, (result.output, result.exception)
    assert "eos: updated" in result.output
    assert not list(clone.rglob("*.a"))
    assert (clone / "_ebuild" / "core" / "task.o").is_file()


def test_switching_branch_with_setup_expires_the_archives(clone, tmp_path):
    result = CliRunner().invoke(
        cli, ["setup", "--eos-branch", "v2", "--eboot-path", str(tmp_path)])

    assert result.exit_code == 0, (result.output, result.exception)
    assert not list(clone.rglob("*.a"))


def test_failed_update_keeps_the_archives(clone, tmp_path):
    shutil.move(str(tmp_path / "origin"), str(tmp_path / "gone"))

    result = CliRunner().invoke(cli, ["repos", "update", "eos"])

    assert "eos: failed" in result.output
    assert _cached_repo_libraries(clone)[1] == ["eos"]
