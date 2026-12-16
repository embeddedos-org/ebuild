# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Config entries written by DepsManager, and what status() reads from git."""

import shutil
import subprocess

import pytest
import yaml

from ebuild.deps import manager as manager_mod
from ebuild.deps.manager import DepsManager


@pytest.fixture
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr(manager_mod, "EBUILD_CONFIG_PATH", tmp_path / "config.yaml")
    monkeypatch.setattr(manager_mod, "ensure_ebuild_home", lambda: tmp_path)
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(tmp_path / "cache"))
    return DepsManager()


def _link(manager, tmp_path):
    (tmp_path / "src").mkdir()
    manager.link("eos", str(tmp_path / "src"))


@pytest.mark.parametrize("change, key", [
    (lambda m, tmp: m.set_url("eos", "https://example.com/e.git"), "url"),
    (lambda m, tmp: m.set_branch("eos", "dev"), "branch"),
    (_link, "path"),
])
@pytest.mark.parametrize("config", [{}, {"repos": {}}, {"repos": {"eos": {"keep": 1}}}])
def test_a_change_creates_or_extends_the_entry(manager, tmp_path, change, key, config):
    manager._config = config
    kept = dict(config.get("repos", {}).get("eos", {}))

    change(manager, tmp_path)

    saved = yaml.safe_load((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    entry = saved["repos"]["eos"]
    assert entry.pop(key)
    assert entry == kept


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_status_reports_branch_and_commit(manager, tmp_path):
    clone = tmp_path / "cache" / "eos"
    clone.mkdir(parents=True)

    def git(*args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgsign=false", *args],
            cwd=clone, check=True, capture_output=True, text=True,
        ).stdout.strip()

    git("init")
    git("checkout", "-b", "topic")
    info = manager.status()[0]
    assert (info["git_branch"], info["git_commit"]) == ("(unknown)", "(unknown)")

    git("commit", "--allow-empty", "-m", "one")
    info = manager.status()[0]
    assert info["git_branch"] == "topic"
    assert info["git_commit"] == git("rev-parse", "--short", "HEAD")


def test_status_without_git_installed(manager, tmp_path, monkeypatch):
    (tmp_path / "cache" / "eos").mkdir(parents=True)

    def missing(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(manager_mod.subprocess, "run", missing)
    info = manager.status()[0]
    assert (info["git_branch"], info["git_commit"]) == ("(unknown)", "(unknown)")
