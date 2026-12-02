# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Branch mode strips the user's own eos checkout in place.

It must remove only files git tracks and commit only tracked changes:
an untracked or ignored file in that checkout (local config, build output)
is the user's, not the generator's, and deleting it is unrecoverable.
"""

import shutil
import subprocess

import pytest

from ebuild.eos_ai.eos_project_generator import EosProjectGenerator, ProjectManifest


pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=str(repo), check=True, capture_output=True, text=True,
    ).stdout


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "eos"
    (repo / "kernel").mkdir(parents=True)
    (repo / "drivers").mkdir()
    (repo / "CMakeLists.txt").write_text("project(eos)\n")
    (repo / "kernel" / "core.c").write_text("int core;\n")
    (repo / "drivers" / "uart.c").write_text("int uart;\n")
    (repo / ".gitignore").write_text("build/\n")
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "commit", "-q", "-m", "init")
    return repo


def _create_branch(repo):
    manifest = ProjectManifest(eos_dirs=["kernel"])
    generator = EosProjectGenerator(eos_repo=str(repo))
    # The commit inside _create_branch needs an identity in a bare CI env.
    _git(repo, "config", "user.name", "t")
    _git(repo, "config", "user.email", "t@example.invalid")
    return generator._create_branch(repo, manifest, "customer/test", "eos")


def test_untracked_and_ignored_files_survive_and_are_not_committed(repo):
    (repo / "build").mkdir()
    (repo / "build" / "local.env").write_text("SECRET=1\n")      # ignored
    (repo / "notes.txt").write_text("mine\n")                     # untracked
    (repo / "kernel" / "scratch.c").write_text("int wip;\n")      # untracked, kept dir

    _create_branch(repo)

    assert (repo / "build" / "local.env").read_text() == "SECRET=1\n"
    assert (repo / "notes.txt").read_text() == "mine\n"
    assert (repo / "kernel" / "scratch.c").exists()
    committed = set(_git(repo, "ls-files").split())
    assert committed == {"CMakeLists.txt", "kernel/core.c"}


def test_tracked_files_outside_the_manifest_are_removed(repo):
    _create_branch(repo)
    assert not (repo / "drivers").exists()
    assert (repo / "kernel" / "core.c").exists()
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "customer/test"


def test_uncommitted_tracked_changes_are_refused(repo):
    (repo / "kernel" / "core.c").write_text("int edited;\n")
    with pytest.raises(RuntimeError, match="uncommitted changes"):
        _create_branch(repo)
    assert (repo / "kernel" / "core.c").read_text() == "int edited;\n"
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() != "customer/test"


def test_a_submodule_outside_the_manifest_does_not_crash(repo, tmp_path):
    # git ls-files lists a submodule as its directory path; unlinking it
    # raised and left the checkout half-stripped on the new branch.
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "lib.c").write_text("int lib;\n")
    _git(sub, "init", "-q")
    _git(sub, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
    _git(sub, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "commit", "-q", "-m", "sub")
    _git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q",
         str(sub), "extsub")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "commit", "-q", "-m", "add submodule")

    _create_branch(repo)

    assert (repo / "extsub" / "lib.c").exists()
    assert not (repo / "drivers").exists()
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "customer/test"
