# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``~`` works in every place a repository path can be configured.

``cache_dir: "~/.ebuild/repos"`` is the documented default and was expanded.
``path: ~/src/eos`` in the same file was not: it named a directory called
``~``, did not exist, and the lookup moved on without a word to the cached
clone, so the build used other sources than the ones configured.
"""

import pytest

from ebuild.deps import manager as manager_mod
from ebuild.deps.manager import DepsManager


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / "src" / "eos").mkdir(parents=True)
    (home / "cache" / "eos").mkdir(parents=True)
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))
    for name in ("EBUILD_REPOS_DIR", "EBUILD_EOS_PATH", "EBUILD_EBOOT_PATH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(manager_mod, "EBUILD_CONFIG_PATH", home / "config.yaml")
    monkeypatch.setattr(manager_mod, "ensure_ebuild_home", lambda: home)
    (home / "config.yaml").write_text("cache_dir: ~/cache\n", encoding="utf-8")
    return home


def test_path_in_the_config_file(home):
    (home / "config.yaml").write_text(
        "cache_dir: ~/cache\nrepos:\n  eos: {path: ~/src/eos}\n", encoding="utf-8"
    )
    assert DepsManager().get_repo_path("eos") == (home / "src" / "eos").resolve()


def test_path_in_the_environment(home, monkeypatch):
    monkeypatch.setenv("EBUILD_EOS_PATH", "~/src/eos")
    assert DepsManager().get_repo_path("eos") == (home / "src" / "eos").resolve()


def test_path_given_as_an_override(home):
    manager = DepsManager(cli_overrides={"eos": "~/src/eos"})
    assert manager.get_repo_path("eos") == (home / "src" / "eos").resolve()


def test_cache_directory_in_the_environment(home, monkeypatch):
    monkeypatch.setenv("EBUILD_REPOS_DIR", "~/cache")
    assert DepsManager().cache_dir == home / "cache"
