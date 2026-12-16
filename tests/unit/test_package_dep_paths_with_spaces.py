# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A package with a dependency builds under a directory with a space.

The dependency's include and lib directories are absolute paths added to
CFLAGS and LDFLAGS. Unquoted, ``-I/home/me/my project/...`` split in two, and
CMake failed its first compiler check with "input file not found".
"""

import shutil
from pathlib import Path

import pytest

from ebuild.packages.builder import PackageBuilder
from ebuild.packages.cache import PackageCache
from ebuild.packages.recipe import PackageRecipe


def test_flags_for_a_spaced_path_are_quoted(tmp_path):
    dep = tmp_path / "my project" / "install"
    env = PackageBuilder(PackageCache(tmp_path))._build_env([dep])
    assert f'"-I{dep / "include"}"' in env["CFLAGS"]
    assert f'"-L{dep / "lib"}"' in env["LDFLAGS"]


def test_flags_for_an_ordinary_path_are_not_quoted(tmp_path, monkeypatch):
    monkeypatch.delenv("CFLAGS", raising=False)
    dep = Path("deps/install")
    env = PackageBuilder(PackageCache(tmp_path))._build_env([dep])
    assert env["CFLAGS"] == f"-I{dep / 'include'}"


@pytest.mark.skipif(
    not (shutil.which("cmake") and shutil.which("ninja") and shutil.which("gcc")),
    reason="needs cmake, gcc and ninja",
)
def test_a_dependent_package_builds_under_a_spaced_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("CMAKE_GENERATOR", "Ninja")
    cache = PackageCache(tmp_path / "my project" / "packages")

    def package(name, cmake, **files):
        recipe = PackageRecipe(
            name=name, version="1", url="https://example.com/x.tar.gz", checksum="a" * 64
        )
        cache.ensure_dirs(recipe)
        root = cache.src_dir(recipe) / name
        root.mkdir()
        (root / "CMakeLists.txt").write_text(
            f"cmake_minimum_required(VERSION 3.10)\nproject({name} C)\n{cmake}",
            encoding="utf-8")
        for stem, text in files.items():
            (root / stem.replace("_", ".")).write_text(text, encoding="utf-8")
        return recipe

    base = package(
        "base",
        "add_library(base base.c)\ninstall(TARGETS base ARCHIVE DESTINATION lib)\n"
        "install(FILES base.h DESTINATION include)\n",
        base_c="int base(void) { return 0; }\n", base_h="int base(void);\n")
    # Neither directory is named in CMake: both come from CFLAGS and LDFLAGS.
    user = package(
        "user",
        "add_executable(user main.c)\ntarget_link_libraries(user -lbase)\n"
        "install(TARGETS user RUNTIME DESTINATION bin)\n",
        main_c='#include "base.h"\nint main(void) { return base(); }\n')

    builder = PackageBuilder(cache)
    installed = builder.build(user, [builder.build(base)])
    assert [p.stem for p in (installed / "bin").iterdir()] == ["user"]
