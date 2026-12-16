# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild setup --eos-branch X` works on a repository already cloned.

setup() clones with ``--depth 1``, which tracks a single branch. Asking for
another branch or tag afterwards fetched only the first one again and failed:
"pathspec 'dev' did not match any file(s) known to git". These tests run git
against a local origin.
"""

import shutil
import subprocess

import pytest

from ebuild.deps import manager as manager_mod
from ebuild.deps.manager import DepsManager

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="needs git")


def _git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


def _commit(repo, text):
    (repo / "file").write_text(text, encoding="utf-8")
    _git(repo, "add", "file")
    _git(repo, "commit", "-m", text)


@pytest.fixture
def origin(tmp_path):
    repo = tmp_path / "origin"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "checkout", "-b", "master")
    _commit(repo, "one")
    _commit(repo, "master")
    _git(repo, "checkout", "-b", "dev")
    _commit(repo, "v1")
    _git(repo, "tag", "v1")
    _commit(repo, "dev")
    _git(repo, "checkout", "master")
    return repo


@pytest.fixture
def manager(tmp_path, origin, monkeypatch):
    monkeypatch.setattr(manager_mod, "EBUILD_CONFIG_PATH", tmp_path / "config.yaml")
    monkeypatch.setattr(manager_mod, "ensure_ebuild_home", lambda: tmp_path)
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(tmp_path / "cache"))
    manager = DepsManager()
    manager.setup("eos", url=origin.as_uri(), branch="master")
    return manager


def _content(repo):
    return (repo / "file").read_text(encoding="utf-8")


def test_switch_to_another_branch_and_update_it(manager, origin):
    clone = manager.setup("eos", branch="dev")
    assert _content(clone) == "dev"
    assert _git(clone, "rev-parse", "--is-shallow-repository") == "true"

    _git(origin, "checkout", "dev")
    _commit(origin, "dev 2")
    assert manager.update("eos") == {"eos": "updated"}
    assert _content(clone) == "dev 2"


def test_switch_to_a_tag_and_back(manager):
    assert _content(manager.setup("eos", branch="v1")) == "v1"
    assert _content(manager.setup("eos", branch="master")) == "master"


def test_an_unknown_branch_is_still_an_error(manager):
    with pytest.raises(RuntimeError, match="Failed to checkout nosuch"):
        manager.setup("eos", branch="nosuch")
    # The failed attempt must not break later fetches.
    assert _content(manager.setup("eos", branch="dev")) == "dev"


def test_a_full_clone_is_not_made_shallow(manager, origin, tmp_path, monkeypatch):
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(tmp_path / "full"))
    _git(tmp_path, "clone", "--single-branch", "--branch", "master",
         origin.as_uri(), str(tmp_path / "full" / "eos"))
    clone = manager.setup("eos", branch="dev")
    assert _content(clone) == "dev"
    assert _git(clone, "rev-parse", "--is-shallow-repository") == "false"
