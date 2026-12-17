# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A ``$`` in a flag reaches the compiler instead of being read by Ninja.

Ninja expands ``$name`` in a variable's value and rejects ``$(``. Flags from
build.yaml were written into ``cflags =``, ``ldflags =`` and ``libs =`` as
they stood, so ``-Wl,-rpath,'$ORIGIN/../lib'`` silently linked an rpath of
``/../lib``, and a define such as ``-DTAG=$(tag)`` made ninja refuse the whole
build.ninja with "bad $-escape".
"""

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from ebuild.build.ninja_backend import NinjaBackend, PackagePaths
from ebuild.core.config import ProjectConfig, TargetConfig


def _generate(tmp_path):
    config = ProjectConfig(
        name="rpath",
        version="1.0.0",
        targets=[
            TargetConfig(
                name="app", target_type="executable", sources=["main.c"],
                cflags=["-DTAG=$(tag)"], ldflags=["-Wl,-rpath,'$ORIGIN/../lib'"],
                uses=["pkg"],
            ),
            TargetConfig(
                name="plugin", target_type="shared_library", sources=["p.c"],
                ldflags=["-Wl,-rpath,'$ORIGIN'"], uses=["pkg"],
            ),
        ],
        source_dir=tmp_path,
    )
    pkg = PackagePaths(lib_dirs=[Path("/opt/$pkg/lib")], libraries=["z"])
    build_dir = tmp_path / "_build"
    NinjaBackend(config, build_dir, SimpleNamespace(cc="cc", cxx="c++", ar="ar"),
                 package_paths={"pkg": pkg}).generate()
    return build_dir / "build.ninja"


def test_dollar_signs_in_flags_are_escaped_for_ninja(tmp_path):
    lines = _generate(tmp_path).read_text(encoding="utf-8").splitlines()

    assert "  cflags = -DTAG=$$(tag)" in lines
    ldflags = [line for line in lines if line.startswith("  ldflags = ")]
    assert any("-Wl,-rpath,'$$ORIGIN/../lib'" in line for line in ldflags)
    assert any("-Wl,-rpath,'$$ORIGIN'" in line for line in ldflags)
    lib_dir = str(Path("/opt/$pkg/lib")).replace("$", "$$")
    assert all(f"-L{lib_dir}" in line for line in ldflags)


def test_compile_commands_keep_the_flag_as_written(tmp_path):
    build_ninja = _generate(tmp_path)
    text = (build_ninja.parent / "compile_commands.json").read_text(encoding="utf-8")

    assert "-DTAG=$(tag)" in text
    assert "$$" not in text


@pytest.mark.skipif(shutil.which("ninja") is None, reason="needs ninja")
def test_ninja_accepts_the_manifest(tmp_path):
    build_ninja = _generate(tmp_path)
    result = subprocess.run(
        ["ninja", "-f", str(build_ninja), "-t", "commands"],
        cwd=str(tmp_path), capture_output=True, text=True,
    )

    assert result.returncode == 0, result.stderr + result.stdout
    assert "-DTAG=$(tag)" in result.stdout
    assert "-Wl,-rpath,'$ORIGIN/../lib'" in result.stdout
