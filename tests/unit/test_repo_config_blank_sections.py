# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A section left empty in ~/.ebuild/config.yaml falls back to its default.

docs/dependency-management.md tells the user to edit the file directly. A key
whose value was deleted or commented out loads as None, and every command
that looks up a repository then ended in a TypeError or AttributeError.
"""

import pytest

from ebuild.deps import DEFAULT_CONFIG
from ebuild.deps import manager as manager_mod
from ebuild.deps.manager import DepsManager


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    monkeypatch.setattr(manager_mod, "EBUILD_CONFIG_PATH", path)
    monkeypatch.setattr(manager_mod, "ensure_ebuild_home", lambda: tmp_path)
    for name in ("EBUILD_REPOS_DIR", "EBUILD_EOS_PATH", "EBUILD_EBOOT_PATH"):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.mark.parametrize("text", [
    "repos:\n",
    "repos:\n  eos:\n  eboot:\n",
    "cache_dir:\n",
])
def test_a_blank_section_means_the_default(config_file, text):
    config_file.write_text(text, encoding="utf-8")
    manager = DepsManager()

    assert manager.config["repos"]["eos"] == DEFAULT_CONFIG["repos"]["eos"]
    assert str(manager.cache_dir) == DEFAULT_CONFIG["cache_dir"]
    assert [entry["name"] for entry in manager.status()] == ["eos", "eboot"]


def test_filling_a_blank_section_does_not_alias_the_defaults(config_file):
    config_file.write_text("repos:\n  eos:\n", encoding="utf-8")
    DepsManager().set_branch("eos", "feature")
    assert DEFAULT_CONFIG["repos"]["eos"]["branch"] == "master"


def test_values_beside_a_blank_section_are_kept(config_file):
    config_file.write_text(
        "repos:\n  eos:\n  eboot: {url: 'https://example.com/b.git'}\n", encoding="utf-8"
    )
    repos = DepsManager().config["repos"]
    assert repos["eboot"] == {"url": "https://example.com/b.git"}
    assert repos["eos"]["url"] == DEFAULT_CONFIG["repos"]["eos"]["url"]
