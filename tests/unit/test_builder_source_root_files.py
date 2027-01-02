# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Top-level files count when choosing a package's source root.

``PackageBuilder`` descends into the extracted archive's only top-level
entry when that entry is a directory (``zlib-1.2.13/``). It used to count
only directories, so a flat archive with its sources at the top plus exactly
one subdirectory (``CMakeLists.txt``, ``mini.c``, ``include/``) was built
from ``include/`` instead of from the archive root.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import ebuild.packages.builder as builder_mod
from ebuild.packages.builder import PackageBuilder
from ebuild.packages.cache import PackageCache
from ebuild.packages.recipe import PackageRecipe


class _FakeRun:
    def __init__(self):
        self.calls = []

    def __call__(self, cmd, cwd=None, env=None, **kwargs):
        self.calls.append(SimpleNamespace(cmd=list(cmd), cwd=cwd, env=env))
        return SimpleNamespace(returncode=0)


@pytest.fixture
def fake_run(monkeypatch):
    runner = _FakeRun()
    monkeypatch.setattr(builder_mod.subprocess, "run", runner)
    return runner


@pytest.fixture
def cache(tmp_path):
    return PackageCache(tmp_path / "packages")


def _recipe():
    return PackageRecipe(
        name="mini",
        version="1.0.0",
        url="https://example.com/mini-1.0.0.tar.gz",
        checksum="a" * 64,
        build_system="cmake",
    )


def _source_arg(call):
    """The value cmake was given for -S."""
    return call.cmd[call.cmd.index("-S") + 1]


def test_top_level_files_beside_one_subdirectory_keep_src_dir_as_root(
    cache, fake_run
):
    recipe = _recipe()
    cache.ensure_dirs(recipe)
    src = cache.src_dir(recipe)
    (src / "CMakeLists.txt").write_text("", encoding="utf-8")
    (src / "mini.c").write_text("", encoding="utf-8")
    (src / "include").mkdir()

    PackageBuilder(cache, jobs=1).build(recipe)

    assert _source_arg(fake_run.calls[0]) == str(src)


def test_single_file_only_archive_uses_src_dir(cache, fake_run):
    recipe = _recipe()
    cache.ensure_dirs(recipe)
    src = cache.src_dir(recipe)
    (src / "CMakeLists.txt").write_text("", encoding="utf-8")

    PackageBuilder(cache, jobs=1).build(recipe)

    assert _source_arg(fake_run.calls[0]) == str(src)


@pytest.mark.parametrize("junk", ["._mini-1.0.0", ".DS_Store", "__MACOSX/"])
def test_macos_leftovers_beside_the_single_directory_are_ignored(
    cache, fake_run, junk
):
    recipe = _recipe()
    cache.ensure_dirs(recipe)
    src = cache.src_dir(recipe)
    (src / "mini-1.0.0").mkdir()
    (src / "mini-1.0.0" / "CMakeLists.txt").write_text("", encoding="utf-8")
    if junk.endswith("/"):
        (src / junk.rstrip("/")).mkdir()
    else:
        (src / junk).write_bytes(b"\x00")

    PackageBuilder(cache, jobs=1).build(recipe)

    assert _source_arg(fake_run.calls[0]) == str(src / "mini-1.0.0")
