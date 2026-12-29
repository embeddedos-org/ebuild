# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Packages of a cross project are built with the project's toolchain.

``PackageBuilder`` forwards ``toolchain_env`` to every package build, but
``_install_packages`` never passed one, so a package of an arm-none-eabi
project was compiled by the host compiler and then linked into the target.
"""

from types import SimpleNamespace

import pytest

from ebuild.cli import commands
from ebuild.cli.logger import Logger
from ebuild.core.config import ToolchainConfig

pytestmark = pytest.mark.ebuild


def _install_with(tmp_path, monkeypatch, toolchain):
    src = tmp_path / "project"
    (src / "recipes").mkdir(parents=True)
    seen = {}

    class RecordingBuilder:
        def __init__(self, cache, toolchain_env=None, jobs=0, verbose=False):
            seen["toolchain_env"] = toolchain_env

    class EmptyResolver:
        def __init__(self, registry):
            pass

        def resolve(self, requested, lockfile=None):
            return []

    monkeypatch.setattr(commands, "PackageBuilder", RecordingBuilder)
    monkeypatch.setattr(commands, "PackageResolver", EmptyResolver)
    monkeypatch.setattr(commands, "_find_recipe_dirs", lambda root: [src / "recipes"])
    cfg = SimpleNamespace(
        packages=[SimpleNamespace(name="zlib", version=None)],
        source_dir=src,
        toolchain=toolchain,
    )
    commands._install_packages(cfg, tmp_path / "build", Logger())
    return seen["toolchain_env"]


def test_cross_project_packages_get_the_cross_compiler(tmp_path, monkeypatch):
    toolchain = ToolchainConfig(compiler="gcc", prefix="arm-none-eabi-")
    env = _install_with(tmp_path, monkeypatch, toolchain)
    assert env == {
        "CC": "arm-none-eabi-gcc",
        "CXX": "arm-none-eabi-g++",
        "AR": "arm-none-eabi-ar",
    }


def test_host_project_leaves_the_compiler_environment_alone(tmp_path, monkeypatch):
    assert not _install_with(tmp_path, monkeypatch, None)
