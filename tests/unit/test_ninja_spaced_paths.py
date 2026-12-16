# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Paths containing a space survive into the compile and link commands.

The outputs and inputs of a build statement were escaped, but the flags were
not: ``-I<dir with a space>`` reached the compiler as two arguments. Every
project checked out under such a directory failed as soon as it used a
package, because the package's include and lib directories are absolute.
"""

import json
import shlex
import shutil
import subprocess
import sys

import pytest

from ebuild.build.dispatch import ninja_command
from ebuild.build.layout import executable_output_path
from ebuild.build.ninja_backend import NinjaBackend, PackagePaths
from ebuild.build.toolchain import ResolvedToolchain
from ebuild.core.config import ProjectConfig, TargetConfig


def _split(command):
    """Split a command the way the host's compiler would receive it."""
    if sys.platform != "win32":
        return shlex.split(command)
    import ctypes
    from ctypes import wintypes

    parse = ctypes.windll.shell32.CommandLineToArgvW
    parse.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    parse.restype = ctypes.POINTER(wintypes.LPWSTR)
    count = ctypes.c_int()
    argv = parse(command, ctypes.byref(count))
    return [argv[i] for i in range(count.value)]


def _project(tmp_path, **toolchain):
    root = tmp_path / "my project"
    (root / "my inc").mkdir(parents=True)
    pkg = root / "_build" / "packages" / "z-1" / "install"
    config = ProjectConfig(
        name="p", version="1", source_dir=root,
        targets=[TargetConfig(name="app", target_type="executable",
                              sources=["my src/main.c"], includes=["my inc"],
                              uses=["z"])],
    )
    build_dir = root / "_build"
    NinjaBackend(
        config, build_dir, ResolvedToolchain(**toolchain),
        package_paths={"z": PackagePaths(
            include_dirs=[pkg / "include"], lib_dirs=[pkg / "lib"], libraries=["z"])},
    ).generate()
    return root, build_dir, pkg


def _variable(build_dir, name):
    text = (build_dir / "build.ninja").read_text(encoding="utf-8")
    [value] = {l.split(" = ", 1)[1] for l in text.splitlines()
               if l.strip().startswith(f"{name} = ")}
    return value


def test_include_library_and_sysroot_flags_are_single_arguments(tmp_path):
    _, build_dir, pkg = _project(tmp_path, sysroot="/opt/my sysroot")

    assert _split("x " + _variable(build_dir, "cflags"))[1:] == [
        "--sysroot=/opt/my sysroot", "-Imy inc", f"-I{pkg / 'include'}",
    ]
    assert _split("x " + _variable(build_dir, "ldflags"))[1:] == [
        "--sysroot=/opt/my sysroot", f"-L{pkg / 'lib'}",
    ]


def test_compile_commands_split_back_into_the_real_arguments(tmp_path):
    _, build_dir, pkg = _project(tmp_path)
    [entry] = json.loads((build_dir / "compile_commands.json").read_text(encoding="utf-8"))

    argv = _split(entry["command"])
    assert argv[:3] == ["gcc", "-Imy inc", f"-I{pkg / 'include'}"]
    assert argv[3:5] == ["-c", "my src/main.c"]
    assert argv[5] == "-o" and len(argv) == 7
    assert entry["file"] == "my src/main.c"


def test_a_compiler_installed_under_a_spaced_directory_is_quoted(tmp_path, monkeypatch):
    tool = "/opt/Arm GNU/bin/arm-none-eabi-gcc"
    monkeypatch.setattr(shutil, "which", lambda name, *a, **k: name if name == tool else None)
    _, build_dir, _ = _project(tmp_path, cc=tool)
    assert _split(_variable(build_dir, "cc")) == [tool]


def test_a_launcher_in_front_of_the_compiler_is_not_quoted(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name, *a, **k: None)
    _, build_dir, _ = _project(tmp_path, cc="ccache gcc")
    assert _variable(build_dir, "cc") == "ccache gcc"


@pytest.mark.parametrize("arg", ["-Iinclude", '-I"my inc"', "-I'my inc'"])
def test_arguments_that_need_no_quoting_are_unchanged(arg):
    from ebuild.build.ninja_backend import quote_path_argument

    assert quote_path_argument(arg) == arg


def _tools_available():
    if not shutil.which("gcc"):
        return False
    try:
        return subprocess.run(
            ninja_command() + ["--version"], capture_output=True
        ).returncode == 0
    except OSError:
        return False


@pytest.mark.skipif(not _tools_available(), reason="needs gcc and ninja")
def test_a_project_in_a_spaced_directory_builds(tmp_path):
    root, build_dir, pkg = _project(tmp_path)
    (root / "my src").mkdir()
    (root / "my src" / "main.c").write_text(
        '#include "v.h"\n#include "pkg.h"\nint main(void) { return V + P; }\n',
        encoding="utf-8")
    (root / "my inc" / "v.h").write_text("#define V 1\n", encoding="utf-8")
    (pkg / "include").mkdir(parents=True)
    (pkg / "include" / "pkg.h").write_text("#define P -1\n", encoding="utf-8")
    (pkg / "lib").mkdir()
    # An empty archive is enough for -lz to resolve in the -L directory.
    (pkg / "lib" / "libz.a").write_bytes(b"!<arch>\n")

    built = subprocess.run(
        ninja_command() + ["-f", str(build_dir / "build.ninja")],
        cwd=root, capture_output=True, text=True,
    )
    assert built.returncode == 0, built.stdout + built.stderr
    assert subprocess.run([str(executable_output_path(build_dir, "app"))]).returncode == 0
