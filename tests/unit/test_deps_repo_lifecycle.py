# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild repos` status, update, link and unlink, and re-running setup.

These operations had no direct test. They decide which eos/eboot checkout a
build uses, and `update` runs `git pull` in it, so the tests drive real git
repositories in a temporary directory. The remotes are local paths: nothing
here touches the network or the developer's own ~/.ebuild.
"""

import subprocess

import pytest
import yaml
from click.testing import CliRunner

import ebuild.deps.manager as manager_module
from ebuild.cli.commands import cli
from ebuild.deps import DEFAULT_EBOOT_REPO_URL
from ebuild.deps.manager import DepsManager


def _git(repo, *args):
    """Run git in *repo* and return its stripped stdout."""
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def _commit(repo, message):
    """Add an empty commit to *repo* and return its full hash."""
    _git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture(autouse=True)
def config_path(tmp_path, monkeypatch):
    """Keep DepsManager off ~/.ebuild, and git off the host's configuration."""
    home = tmp_path / "ebuild-home"
    home.mkdir()
    config = home / "config.yaml"
    monkeypatch.setattr(manager_module, "ensure_ebuild_home", lambda: home)
    monkeypatch.setattr(manager_module, "EBUILD_CONFIG_PATH", config)
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(home / "repos"))
    monkeypatch.delenv("EBUILD_EOS_PATH", raising=False)
    monkeypatch.delenv("EBUILD_EBOOT_PATH", raising=False)

    git_config = tmp_path / "gitconfig"
    # pull.rebase=false: a plain `git pull` would merge diverged history, so
    # only update()'s own --ff-only can be what refuses it.
    git_config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.invalid\n"
        "[pull]\n\trebase = false\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(git_config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # Set when the suite runs from a git hook; they would redirect `git -C`.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)
    return config


@pytest.fixture
def remote(tmp_path):
    """A repository standing in for the eos remote, with one commit."""
    repo = tmp_path / "remote-eos"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/master")
    _commit(repo, "first")
    return repo


@pytest.fixture
def clone(remote):
    """The cached eos clone, made by `setup` from the local remote."""
    return DepsManager().setup("eos", url=str(remote), shallow=False)


def _status_of(name):
    return {entry["name"]: entry for entry in DepsManager().status()}[name]


# -- link / unlink ---------------------------------------------------------


def test_link_persists_and_wins_over_the_cached_clone(clone, tmp_path):
    checkout = tmp_path / "my-eos"
    checkout.mkdir()

    DepsManager().link("eos", str(checkout))

    # A new instance: the link has to survive in config.yaml.
    assert DepsManager().get_repo_path("eos") == checkout.resolve()


def test_link_stores_an_absolute_path(tmp_path, monkeypatch, config_path):
    """A relative link must not change meaning with the working directory."""
    (tmp_path / "my-eos").mkdir()
    monkeypatch.chdir(tmp_path)

    DepsManager().link("eos", "my-eos")

    saved = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    assert saved["repos"]["eos"]["path"] == str((tmp_path / "my-eos").resolve())


def test_link_to_a_missing_directory_is_refused_and_not_saved(tmp_path):
    with pytest.raises(FileNotFoundError, match="does not exist"):
        DepsManager().link("eos", str(tmp_path / "nowhere"))

    assert _status_of("eos")["config_path"] is None


def test_unlink_goes_back_to_the_cached_clone(clone, tmp_path):
    checkout = tmp_path / "my-eos"
    checkout.mkdir()
    DepsManager().link("eos", str(checkout))

    DepsManager().unlink("eos")

    assert DepsManager().get_repo_path("eos") == clone


def test_unlink_twice_is_harmless(clone):
    """The first unlink removes the key, so the second finds none."""
    DepsManager().unlink("eos")
    DepsManager().unlink("eos")

    assert DepsManager().get_repo_path("eos") == clone


# -- update ----------------------------------------------------------------


def test_update_fast_forwards_the_clone(remote, clone):
    new_head = _commit(remote, "second")
    assert _git(clone, "rev-parse", "HEAD") != new_head

    assert DepsManager().update("eos") == {"eos": "updated"}

    assert _git(clone, "rev-parse", "HEAD") == new_head


def test_update_without_a_name_covers_every_known_repo(remote, clone):
    new_head = _commit(remote, "second")

    assert DepsManager().update() == {"eos": "updated", "eboot": "not cloned"}

    assert _git(clone, "rev-parse", "HEAD") == new_head


def test_update_leaves_a_linked_repo_alone(remote, clone, tmp_path):
    before = _git(clone, "rev-parse", "HEAD")
    _commit(remote, "second")
    checkout = tmp_path / "my-eos"
    checkout.mkdir()
    DepsManager().link("eos", str(checkout))

    assert DepsManager().update("eos") == {"eos": "linked (skipped)"}

    assert _git(clone, "rev-parse", "HEAD") == before


def test_update_reports_diverged_history_and_keeps_local_commits(remote, clone):
    """--ff-only: a local commit must never be merged or thrown away."""
    _commit(remote, "upstream work")
    local_head = _commit(clone, "local work")

    result = DepsManager().update("eos")["eos"]

    assert result.startswith("failed: ")
    assert result != "failed: ", "git's own message is missing"
    assert _git(clone, "rev-parse", "HEAD") == local_head


# -- status ----------------------------------------------------------------


def test_status_before_setup_shows_the_defaults():
    entry = _status_of("eboot")

    assert entry["url"] == DEFAULT_EBOOT_REPO_URL
    assert entry["branch"] == "master"
    assert entry["cached"] is False
    assert entry["cache_location"] is None
    assert "git_commit" not in entry


def test_status_describes_the_clone(remote, clone):
    """The configured branch and the checked-out one are reported apart."""
    DepsManager().set_branch("eos", "develop")

    entry = _status_of("eos")

    assert entry["url"] == str(remote)
    assert entry["branch"] == "develop"
    assert entry["cached"] is True
    assert entry["cache_location"] == str(clone)
    assert entry["git_branch"] == "master"
    assert entry["git_commit"] == _git(clone, "rev-parse", "--short", "HEAD")


# -- setup on an existing clone --------------------------------------------


def test_setup_again_switches_the_clone_to_a_new_branch(remote, clone):
    """The branch appears after the clone, so setup has to fetch it."""
    _git(remote, "checkout", "-q", "-b", "develop")
    develop_head = _commit(remote, "on develop")

    DepsManager().setup("eos", branch="develop")

    assert _git(clone, "rev-parse", "--abbrev-ref", "HEAD") == "develop"
    assert _git(clone, "rev-parse", "HEAD") == develop_head


def test_setup_with_an_unknown_branch_fails_and_keeps_the_clone(clone):
    before = _git(clone, "rev-parse", "HEAD")

    with pytest.raises(RuntimeError, match="Failed to checkout no-such-branch"):
        DepsManager().setup("eos", branch="no-such-branch")

    assert _git(clone, "rev-parse", "--abbrev-ref", "HEAD") == "master"
    assert _git(clone, "rev-parse", "HEAD") == before


# -- command line ----------------------------------------------------------


def _repos(*args):
    result = CliRunner().invoke(cli, ["repos", *args])
    assert result.exit_code == 0, result.output
    return result.output


def test_cli_link_status_unlink_round_trip(tmp_path):
    checkout = tmp_path / "my-eos"
    checkout.mkdir()
    linked_line = f"Linked: {checkout.resolve()}"

    _repos("link", "eos", str(checkout))
    assert linked_line in _repos("status")

    _repos("unlink", "eos")
    assert "Linked:" not in _repos("status")


def test_cli_update_pulls_and_status_shows_the_new_commit(remote, clone):
    _commit(remote, "second")

    assert "eos: updated" in _repos("update", "eos")

    assert _git(remote, "rev-parse", "--short", "HEAD") in _repos("status")
