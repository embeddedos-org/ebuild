# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild setup --eos-path`` / ``repos link`` must reach the compiler.

The documented resolution order puts an environment override and a linked
checkout before the cached clone, and the build only looked at the clone.
"""

import pytest

import ebuild.deps
from ebuild.cli import commands
from ebuild.core.config import ConfigError
from ebuild.deps import manager
from ebuild.deps.manager import DepsManager


@pytest.fixture
def ebuild_home(tmp_path, monkeypatch):
    """An isolated ~/.ebuild, with no overrides inherited from the machine."""
    home = tmp_path / "home" / ".ebuild"
    for module in (ebuild.deps, manager):
        monkeypatch.setattr(module, "EBUILD_REPOS_DIR", home / "repos")
        monkeypatch.setattr(module, "EBUILD_CONFIG_PATH", home / "config.yaml")
    monkeypatch.setattr(ebuild.deps, "EBUILD_HOME", home)
    monkeypatch.setitem(ebuild.deps.DEFAULT_CONFIG, "cache_dir", str(home / "repos"))
    for variable in ("EBUILD_EOS_PATH", "EBUILD_EBOOT_PATH", "EBUILD_REPOS_DIR"):
        monkeypatch.delenv(variable, raising=False)
    return home


def make_repo(path):
    (path / "hal" / "include").mkdir(parents=True)
    return path


def eos_includes():
    paths = commands._workspace_repo_paths()
    return paths["eos"].include_dirs if "eos" in paths else None


def test_linked_checkout_is_used(ebuild_home, tmp_path):
    checkout = make_repo(tmp_path / "my-eos")
    DepsManager().link("eos", str(checkout))
    assert eos_includes() == [checkout / "hal" / "include"]


def test_environment_override_is_used(ebuild_home, tmp_path, monkeypatch):
    checkout = make_repo(tmp_path / "env-eos")
    monkeypatch.setenv("EBUILD_EOS_PATH", str(checkout))
    assert eos_includes() == [checkout / "hal" / "include"]


def test_linked_checkout_wins_over_the_clone(ebuild_home, tmp_path):
    make_repo(ebuild_home / "repos" / "eos")
    checkout = make_repo(tmp_path / "my-eos")
    DepsManager().link("eos", str(checkout))
    assert eos_includes() == [checkout / "hal" / "include"]


def test_cached_clone_is_still_used_without_an_override(ebuild_home):
    clone = make_repo(ebuild_home / "repos" / "eos")
    assert eos_includes() == [clone / "hal" / "include"]


def test_nothing_available_is_an_empty_mapping(ebuild_home):
    assert commands._workspace_repo_paths() == {}


@pytest.mark.parametrize("linked", [True, False])
def test_only_a_linked_checkout_is_rebuilt(ebuild_home, tmp_path, monkeypatch, linked):
    """A developer edits a linked checkout; its archives must not go stale."""
    repo = make_repo(tmp_path / "my-eos" if linked else ebuild_home / "repos" / "eos")
    (repo / "CMakeLists.txt").write_text("project(eos C)\n", encoding="utf-8")
    (repo / "_ebuild").mkdir()
    (repo / "_ebuild" / "libeos.a").write_bytes(b"!<arch>\n")
    if linked:
        DepsManager().link("eos", str(repo))
    ran = []
    monkeypatch.setattr(commands.shutil, "which", lambda _name: "cmake")
    monkeypatch.setattr(commands.subprocess, "run", lambda cmd, **_kw: ran.append(cmd))

    paths = commands._workspace_repo_paths()

    assert paths["eos"].libraries == ["eos"]
    assert any("--build" in cmd for cmd in ran) is linked


def test_unreadable_config_is_a_configuration_error(ebuild_home):
    ebuild_home.mkdir(parents=True)
    (ebuild_home / "config.yaml").write_text("repos: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="config.yaml is not valid YAML"):
        commands._workspace_repo_paths()
