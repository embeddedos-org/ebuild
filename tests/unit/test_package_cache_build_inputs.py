# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Editing how a package is built rebuilds it.

The `.built` marker was compared on name, version and checksum only. Adding a
``configure_args`` entry to a recipe left the old library in place and
`ebuild build` reported the package as cached.
"""

import json
import shutil

import pytest

from ebuild.packages.builder import BuildError, PackageBuilder
from ebuild.packages.cache import PackageCache
from ebuild.packages.recipe import PackageRecipe


def _recipe(**kw):
    return PackageRecipe(
        name="demo", version="1.0", url="https://example.com/demo.tar.gz",
        checksum="a" * 64, **{"configure_args": ["-DFEATURE=1"], **kw},
    )


@pytest.fixture
def cache(tmp_path):
    cache = PackageCache(tmp_path / "packages")
    cache.ensure_dirs(_recipe())
    cache.mark_built(_recipe())
    return cache


@pytest.mark.parametrize("change", [
    {"configure_args": ["-DFEATURE=2"]},
    {"configure_args": []},
    {"build_args": ["V=1"]},
    {"install_args": ["DESTDIR=/x"]},
    {"build_system": "make"},
])
def test_changed_build_instructions_are_not_served_from_the_cache(cache, change):
    assert cache.is_built(_recipe())
    assert not cache.is_built(_recipe(**change))


def test_a_marker_without_recorded_arguments(cache):
    """Markers written by earlier versions do not list the arguments."""
    marker = cache._marker_path(_recipe())
    data = json.loads(marker.read_text(encoding="utf-8"))
    for name in ("configure_args", "build_args", "install_args"):
        data.pop(name, None)
    marker.write_text(json.dumps(data), encoding="utf-8")

    # No arguments now: the old build is still the right one.
    assert cache.is_built(_recipe(configure_args=[]))
    # Arguments now: what the old build used is unknown.
    assert not cache.is_built(_recipe())


def test_a_failed_rebuild_does_not_leave_the_old_build_marked_as_usable(
    cache, monkeypatch
):
    def fail(*args, **kwargs):
        raise BuildError("boom")

    builder = PackageBuilder(cache)
    monkeypatch.setattr(builder, "_run", fail)
    with pytest.raises(BuildError):
        builder.build(_recipe(configure_args=["-DFEATURE=2"]))
    assert not cache.is_built(_recipe())


@pytest.mark.skipif(
    not (shutil.which("cmake") and shutil.which("ninja") and shutil.which("gcc")),
    reason="needs cmake, gcc and ninja",
)
def test_a_removed_cmake_option_is_really_gone(tmp_path, monkeypatch):
    """CMakeCache.txt remembers -D options, so the build tree must go too."""
    monkeypatch.setenv("CMAKE_GENERATOR", "Ninja")
    cache = PackageCache(tmp_path / "packages")
    with_option = _recipe(configure_args=["-DWITH_EXTRA=ON"])
    cache.ensure_dirs(with_option)
    root = cache.src_dir(with_option) / "demo-1.0"
    root.mkdir()
    (root / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.10)\nproject(demo C)\n"
        "option(WITH_EXTRA x OFF)\n"
        "install(FILES demo.h DESTINATION include)\n"
        "if(WITH_EXTRA)\n  install(FILES extra.h DESTINATION include)\nendif()\n",
        encoding="utf-8")
    (root / "demo.h").write_text("", encoding="utf-8")
    (root / "extra.h").write_text("", encoding="utf-8")
    builder = PackageBuilder(cache)

    def headers(recipe):
        return sorted(p.name for p in (builder.build(recipe) / "include").iterdir())

    assert headers(with_option) == ["demo.h", "extra.h"]
    assert headers(_recipe(configure_args=[])) == ["demo.h"]
