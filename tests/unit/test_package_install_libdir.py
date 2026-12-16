# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Packages install their libraries where ebuild looks for them.

The cache, the link flags and PKG_CONFIG_PATH all use ``install/lib``.
CMake's GNUInstallDirs picks ``lib64`` on 64-bit Fedora, RHEL and SUSE, and
meson picks ``lib/<triplet>`` on Debian, so the library was installed, the
package was reported as built, and the link then failed to find it.
"""

import shutil

import pytest

from ebuild.packages.builder import PackageBuilder
from ebuild.packages.cache import PackageCache
from ebuild.packages.recipe import PackageRecipe


def _recipe(**kw):
    return PackageRecipe(
        name="demo", version="1", url="https://example.com/demo.tar.gz",
        checksum="a" * 64, **kw,
    )


@pytest.mark.parametrize("build_system, option", [
    ("cmake", "-DCMAKE_INSTALL_LIBDIR=lib"),
    ("meson", "--libdir=lib"),
])
def test_the_libdir_is_set_and_a_recipe_can_override_it(
    tmp_path, monkeypatch, build_system, option
):
    override = option.rsplit("=", 1)[0] + "=custom"
    recipe = _recipe(build_system=build_system, configure_args=[override])
    cache = PackageCache(tmp_path)
    cache.ensure_dirs(recipe)
    commands = []
    builder = PackageBuilder(cache)
    monkeypatch.setattr(builder, "_run", lambda cmd, *a: commands.append(cmd))

    builder.build(recipe)

    configure = commands[0]
    assert option in configure
    # The last one given wins in both tools.
    assert configure.index(option) < configure.index(override)


@pytest.mark.skipif(
    not (shutil.which("cmake") and shutil.which("ninja") and shutil.which("gcc")),
    reason="needs cmake, gcc and ninja",
)
def test_a_gnuinstalldirs_package_lands_in_lib(tmp_path, monkeypatch):
    monkeypatch.setenv("CMAKE_GENERATOR", "Ninja")
    recipe = _recipe()
    cache = PackageCache(tmp_path / "packages")
    cache.ensure_dirs(recipe)
    root = cache.src_dir(recipe) / "demo"
    root.mkdir()
    (root / "demo.c").write_text("int demo(void) { return 0; }\n", encoding="utf-8")
    (root / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.10)\nproject(demo C)\n"
        "add_library(demo STATIC demo.c)\n"
        # Makes the real module choose as it does on a 64-bit Linux host
        # that is not Debian.
        "set(CMAKE_SYSTEM_NAME Linux)\n"
        "include(GNUInstallDirs)\n"
        "install(TARGETS demo ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})\n",
        encoding="utf-8")

    PackageBuilder(cache).build(recipe)

    assert [p.suffix for p in cache.lib_dir(recipe).iterdir()] == [".a"]
