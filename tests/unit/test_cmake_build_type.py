# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``cmake: {build_type: ...}`` in build.yaml reaches CMake.

The key is in the build.yaml schema (docs/book/book.md, section 8.1) but the
dispatcher never read it, so ``build_type: Release`` configured a build with
no build type, and therefore no optimisation, without a word.
"""

import shutil
import subprocess
from unittest.mock import patch

import pytest

from ebuild.build.dispatch import BackendDispatcher, ninja_command
from ebuild.core.config import load_config


def _commands(tmp_path, config):
    dispatcher = BackendDispatcher(tmp_path, tmp_path / "_build")
    with patch("ebuild.build.dispatch.subprocess.run") as run:
        dispatcher.configure("cmake", config)
        dispatcher.build("cmake", config)
    return [call[0][0] for call in run.call_args_list]


def test_build_type_is_passed_to_configure_and_build(tmp_path):
    config_path = tmp_path / "build.yaml"
    config_path.write_text(
        "project: {name: demo}\ncmake:\n  build_type: Release\n", encoding="utf-8"
    )
    configure, build = _commands(tmp_path, load_config(config_path).backend_config)

    assert "-DCMAKE_BUILD_TYPE=Release" in configure
    assert build[build.index("--config") + 1] == "Release"


def test_an_explicit_define_comes_last_so_it_wins(tmp_path):
    configure, _ = _commands(
        tmp_path, {"build_type": "Release", "defines": {"CMAKE_BUILD_TYPE": "Debug"}}
    )
    types = [arg for arg in configure if arg.startswith("-DCMAKE_BUILD_TYPE=")]
    assert types[-1] == "-DCMAKE_BUILD_TYPE=Debug"


def test_commands_are_unchanged_without_a_build_type(tmp_path):
    configure, build = _commands(tmp_path, {})
    assert configure == ["cmake", "-B", str(tmp_path / "_build"), "-S", str(tmp_path)]
    assert build == ["cmake", "--build", str(tmp_path / "_build")]


def _tools_available():
    if not (shutil.which("cmake") and shutil.which("ninja") and shutil.which("gcc")):
        return False
    return subprocess.run(
        ninja_command() + ["--version"], capture_output=True
    ).returncode == 0


@pytest.mark.skipif(not _tools_available(), reason="needs cmake, gcc and ninja")
def test_cmake_records_the_build_type(tmp_path):
    (tmp_path / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.10)\nproject(demo C)\n"
        "add_executable(demo main.c)\n", encoding="utf-8")
    (tmp_path / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
    config = {"generator": "Ninja", "build_type": "Release"}

    dispatcher = BackendDispatcher(tmp_path, tmp_path / "_build")
    dispatcher.configure("cmake", config)
    dispatcher.build("cmake", config)

    cache = (tmp_path / "_build" / "CMakeCache.txt").read_text(encoding="utf-8")
    assert "CMAKE_BUILD_TYPE:STRING=Release" in cache.replace(":UNINITIALIZED", ":STRING")
