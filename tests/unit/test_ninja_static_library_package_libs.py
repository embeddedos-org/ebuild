# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Packages a static library uses are linked into what links the library.

A static library is an archive and is never linked by itself, so its
``uses`` libraries reached no link line at all: an executable depending on a
library that called into a package failed with undefined references.
"""

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from ebuild.build.layout import executable_output_path
from ebuild.build.ninja_backend import NinjaBackend, PackagePaths, escape_ninja_path
from ebuild.core.config import ProjectConfig, TargetConfig


def _link_edge(ninja: str, build_dir: Path, name: str) -> list:
    """The link statement for executable *name* and its variable lines."""
    head = f"build {escape_ninja_path(executable_output_path(build_dir, name))}: link "
    lines = ninja.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(head))
    edge = [lines[start]]
    for line in lines[start + 1:]:
        if not line.startswith("  "):
            break
        edge.append(line)
    return edge


def _generate(tmp_path, targets, package_paths):
    config = ProjectConfig(name="p", version="1", targets=targets, source_dir=tmp_path)
    build_dir = tmp_path / "_build"
    toolchain = SimpleNamespace(cc="gcc", cxx="g++", ar="ar")
    NinjaBackend(config, build_dir, toolchain, package_paths=package_paths).generate()
    return (build_dir / "build.ninja").read_text(encoding="utf-8"), build_dir


@pytest.mark.parametrize("app_type", ["executable", "test"])
def test_executable_links_the_packages_its_static_library_uses(tmp_path, app_type):
    lib_dir = tmp_path / "zlib" / "lib"
    targets = [
        TargetConfig(name="codec", target_type="static_library",
                     sources=["codec.c"], uses=["zlib"]),
        TargetConfig(name="app", target_type=app_type,
                     sources=["main.c"], depends=["codec"]),
    ]
    ninja, build_dir = _generate(
        tmp_path, targets,
        {"zlib": PackagePaths(lib_dirs=[lib_dir], libraries=["z"])},
    )

    edge = "\n".join(_link_edge(ninja, build_dir, "app"))
    assert "  libs = -lz" in edge
    assert f"-L{lib_dir}" in edge


def test_own_packages_come_before_the_librarys(tmp_path):
    targets = [
        TargetConfig(name="codec", target_type="static_library",
                     sources=["codec.c"], uses=["zlib"]),
        TargetConfig(name="app", target_type="executable",
                     sources=["main.c"], depends=["codec"], uses=["m"]),
    ]
    ninja, build_dir = _generate(
        tmp_path, targets,
        {
            "zlib": PackagePaths(libraries=["z"]),
            "m": PackagePaths(libraries=["m"]),
        },
    )

    assert "  libs = -lm -lz" in _link_edge(ninja, build_dir, "app")


def test_unrelated_static_library_packages_are_not_linked(tmp_path):
    targets = [
        TargetConfig(name="codec", target_type="static_library",
                     sources=["codec.c"], uses=["zlib"]),
        TargetConfig(name="app", target_type="executable", sources=["main.c"]),
    ]
    ninja, build_dir = _generate(
        tmp_path, targets, {"zlib": PackagePaths(libraries=["z"])},
    )

    assert not any("libs =" in line for line in _link_edge(ninja, build_dir, "app"))


@pytest.mark.skipif(
    shutil.which("gcc") is None or shutil.which("ar") is None
    or shutil.which("ninja") is None,
    reason="needs gcc, ar and ninja on PATH",
)
def test_real_build_links_a_static_librarys_package(tmp_path):
    # A stand-in "package": a prebuilt archive with one function in it.
    pkg_lib = tmp_path / "pkg" / "lib"
    pkg_lib.mkdir(parents=True)
    (tmp_path / "pkg" / "answer.c").write_text("int answer(void) { return 42; }\n")
    subprocess.run(["gcc", "-c", str(tmp_path / "pkg" / "answer.c"),
                    "-o", str(tmp_path / "pkg" / "answer.o")], check=True)
    subprocess.run(["ar", "rcs", str(pkg_lib / "libanswer.a"),
                    str(tmp_path / "pkg" / "answer.o")], check=True)

    (tmp_path / "codec.c").write_text(
        "int answer(void);\nint codec(void) { return answer(); }\n")
    (tmp_path / "main.c").write_text(
        "int codec(void);\nint main(void) { return codec() == 42 ? 0 : 1; }\n")
    targets = [
        TargetConfig(name="codec", target_type="static_library",
                     sources=["codec.c"], uses=["answer"]),
        TargetConfig(name="app", target_type="executable",
                     sources=["main.c"], depends=["codec"]),
    ]
    _, build_dir = _generate(
        tmp_path, targets,
        {"answer": PackagePaths(lib_dirs=[pkg_lib], libraries=["answer"])},
    )

    built = subprocess.run(
        ["ninja", "-f", str(build_dir / "build.ninja")],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert built.returncode == 0, built.stdout + built.stderr
    assert subprocess.run([str(executable_output_path(build_dir, "app"))]).returncode == 0
