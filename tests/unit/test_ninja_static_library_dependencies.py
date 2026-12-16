# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Static libraries a target depends on all reach its link line.

An executable linked only the static libraries named in its own ``depends``,
so ``app -> b -> a`` failed with a's symbols undefined, and a shared library
ignored ``depends`` altogether.
"""

import shutil
import subprocess

import pytest

from ebuild.build.dispatch import ninja_command
from ebuild.build.layout import executable_output_path
from ebuild.build.ninja_backend import NinjaBackend
from ebuild.build.toolchain import ResolvedToolchain
from ebuild.core.config import ProjectConfig, TargetConfig


def _static(name, *depends, cflags=()):
    return TargetConfig(name=name, target_type="static_library",
                        sources=[f"{name}.c"], depends=list(depends),
                        cflags=list(cflags))


def _target(kind, *depends):
    return TargetConfig(name="app", target_type=kind, sources=["main.c"],
                        depends=list(depends))


def _generate(tmp_path, *targets):
    config = ProjectConfig(
        name="p", version="1", targets=list(targets), source_dir=tmp_path
    )
    build_dir = tmp_path / "_build"
    NinjaBackend(config, build_dir, ResolvedToolchain()).generate()
    return build_dir


def _archives(build_dir, rule="link"):
    """Archive names on the single *rule* edge, in order."""
    text = (build_dir / "build.ninja").read_text(encoding="utf-8")
    [line] = [l for l in text.splitlines()
              if l.startswith("build ") and f": {rule} " in l]
    inputs = line.split(f": {rule} ", 1)[1].split(" ")
    return [i.replace("\\", "/").rsplit("/", 1)[-1] for i in inputs if i.endswith(".a")]


def _cflags_by_source(build_dir):
    lines = (build_dir / "build.ninja").read_text(encoding="utf-8").splitlines()
    return {
        line.rsplit(": cc ", 1)[1]: lines[i + 1]
        for i, line in enumerate(lines) if ": cc " in line
    }


@pytest.mark.parametrize("kind", ["executable", "test"])
def test_a_library_behind_a_library_is_linked_after_it(tmp_path, kind):
    build_dir = _generate(
        tmp_path, _static("a"), _static("b", "a"), _static("c", "b"),
        _target(kind, "c"),
    )
    assert _archives(build_dir) == ["libc.a", "libb.a", "liba.a"]


def test_a_shared_base_comes_after_every_library_that_needs_it(tmp_path):
    build_dir = _generate(
        tmp_path, _static("base"), _static("x", "base"), _static("y", "base"),
        _target("executable", "base", "x", "y"),
    )
    assert _archives(build_dir) == ["libx.a", "liby.a", "libbase.a"]


def test_an_explicit_repeat_is_kept(tmp_path):
    """``depends: [a, b, a]`` resolves two archives that use each other."""
    build_dir = _generate(
        tmp_path, _static("a"), _static("b"), _target("executable", "a", "b", "a")
    )
    assert _archives(build_dir) == ["liba.a", "libb.a", "liba.a"]


def test_a_shared_library_links_its_static_dependencies(tmp_path):
    build_dir = _generate(
        tmp_path, _static("a"), _static("b", "a"), _target("shared_library", "b")
    )
    assert _archives(build_dir, "link_shared") == ["libb.a", "liba.a"]


def test_objects_that_end_up_in_a_shared_library_are_pic(tmp_path):
    build_dir = _generate(
        tmp_path, _static("a"), _static("b", "a"), _static("off", cflags=["-fno-pic"]),
        _static("other"), _target("shared_library", "b", "off"),
    )
    cflags = _cflags_by_source(build_dir)
    assert "-fPIC" in cflags["a.c"]
    assert "-fPIC" in cflags["b.c"]
    # An explicit choice wins, as it does for a shared library's own sources.
    assert "-fPIC" not in cflags["off.c"]
    # A library no shared library links is compiled as before.
    assert "-fPIC" not in cflags["other.c"]


def _tools_available():
    if not (shutil.which("gcc") and shutil.which("ar")):
        return False
    try:
        return subprocess.run(
            ninja_command() + ["--version"], capture_output=True
        ).returncode == 0
    except OSError:
        return False


@pytest.mark.skipif(not _tools_available(), reason="needs gcc, ar and ninja")
def test_a_library_chain_builds_with_the_real_tools(tmp_path):
    for name, code in {
        "a.c": "int table[2] = {0, 1};\nint a(int i) { return table[i]; }\n",
        "b.c": "int a(int i);\nint b(void) { return a(0); }\n",
        "main.c": "int b(void);\nint main(void) { return b(); }\n",
        "so.c": "int b(void);\nint so(void) { return b(); }\n",
    }.items():
        (tmp_path / name).write_text(code, encoding="utf-8")
    build_dir = _generate(
        tmp_path, _static("a"), _static("b", "a"), _target("executable", "b"),
        TargetConfig(name="so", target_type="shared_library", sources=["so.c"],
                     depends=["b"]),
    )
    built = subprocess.run(
        ninja_command() + ["-f", str(build_dir / "build.ninja")],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert built.returncode == 0, built.stdout + built.stderr
    assert subprocess.run([str(executable_output_path(build_dir, "app"))]).returncode == 0
