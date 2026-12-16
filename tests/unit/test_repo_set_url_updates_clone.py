# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Changing a repository's URL changes where its clone pulls from.

`ebuild repos set-url eos <fork>` wrote the URL to the config, `repos status`
displayed it, and `repos update` reported "updated" after pulling from the
old repository. These tests run git against local repositories.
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
def repos(tmp_path):
    """An upstream repository and a fork that is one commit ahead."""
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    _git(upstream, "init")
    _git(upstream, "checkout", "-b", "master")
    _commit(upstream, "upstream")
    fork = tmp_path / "fork"
    _git(tmp_path, "clone", str(upstream), str(fork))
    _commit(fork, "fork")
    return upstream, fork


@pytest.fixture
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr(manager_mod, "EBUILD_CONFIG_PATH", tmp_path / "config.yaml")
    monkeypatch.setattr(manager_mod, "ensure_ebuild_home", lambda: tmp_path)
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(tmp_path / "cache"))
    return DepsManager()


def test_set_url_then_update_pulls_from_the_new_repository(manager, repos):
    upstream, fork = repos
    clone = manager.setup("eos", url=upstream.as_uri(), branch="master")

    manager.set_url("eos", fork.as_uri())

    assert manager.update("eos") == {"eos": "updated"}
    assert (clone / "file").read_text(encoding="utf-8") == "fork"


def test_setup_with_a_new_url_changes_an_existing_clone(manager, repos):
    upstream, fork = repos
    clone = manager.setup("eos", url=upstream.as_uri(), branch="master")

    manager.setup("eos", url=fork.as_uri())

    assert _git(clone, "remote", "get-url", "origin") == fork.as_uri()
    # setup() does not pull; that is documented and unchanged.
    assert (clone / "file").read_text(encoding="utf-8") == "upstream"


def test_setup_without_a_url_leaves_the_remote_alone(manager, repos):
    """A clone made by hand, over ssh for instance, keeps its own remote."""
    upstream, _ = repos
    clone = manager.setup("eos", url=upstream.as_uri(), branch="master")
    _git(clone, "remote", "set-url", "origin", "ssh://git@example.com/eos.git")

    manager.setup("eos")

    assert _git(clone, "remote", "get-url", "origin") == "ssh://git@example.com/eos.git"


def test_set_url_before_the_first_clone(manager):
    manager.set_url("eos", "https://example.com/eos.git")
    assert manager.config["repos"]["eos"]["url"] == "https://example.com/eos.git"


def test_a_directory_that_is_not_a_clone_does_not_reach_an_outer_one(
    manager, repos, tmp_path
):
    """git -C walks up, so it would have changed the enclosing repository."""
    _git(tmp_path, "init")
    _git(tmp_path, "remote", "add", "origin", "https://example.com/outer.git")
    (tmp_path / "cache" / "eos").mkdir(parents=True)

    manager.set_url("eos", "https://example.com/eos.git")

    assert _git(tmp_path, "remote", "get-url", "origin") == "https://example.com/outer.git"
