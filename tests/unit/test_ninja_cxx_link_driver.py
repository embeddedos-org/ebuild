# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A target containing C++ is linked with the C++ driver.

Every link edge ran ``$cc``. gcc compiles a ``.cpp`` file, but does not link
libstdc++, so a project using anything from the C++ library failed at the link
step with undefined ``std::`` references. ``cxx`` was written to build.ninja
and used by no rule.
"""

import shutil
import subprocess

import pytest

from ebuild.build.dispatch import ninja_command
from ebuild.build.layout import executable_output_path
from ebuild.build.ninja_backend import NinjaBackend
from ebuild.build.toolchain import ResolvedToolchain
from ebuild.core.config import ProjectConfig, TargetConfig

CXX_LIB = '#include <string>\nextern "C" int f(void) { return std::to_string(7).size() - 1; }\n'


def _generate(tmp_path, *targets):
    config = ProjectConfig(
        name="p", version="1", targets=list(targets), source_dir=tmp_path
    )
    build_dir = tmp_path / "_build"
    NinjaBackend(config, build_dir, ResolvedToolchain()).generate()
    return build_dir


def _link_edges(build_dir):
    """Map the output's file name to the bindings of each link edge."""
    edges = {}
    current = None
    for line in (build_dir / "build.ninja").read_text(encoding="utf-8").splitlines():
        if line.startswith("build ") and (": link " in line or ": link_shared " in line):
            out = line[len("build "):].split(": link", 1)[0]
            current = edges.setdefault(out.replace("\\", "/").rsplit("/", 1)[-1], [])
        elif line.startswith("  ") and current is not None:
            current.append(line.strip())
        else:
            current = None
    return edges


def _edge(edges, stem):
    [bindings] = [b for name, b in edges.items() if name.split(".")[0] == stem]
    return bindings


@pytest.mark.parametrize("source", ["main.cpp", "main.cc", "main.cxx", "main.C"])
@pytest.mark.parametrize("kind", ["executable", "test", "shared_library"])
def test_cxx_source_links_with_the_cxx_driver(tmp_path, source, kind):
    build_dir = _generate(
        tmp_path, TargetConfig(name="app", target_type=kind, sources=["x.c", source])
    )
    stem = "libapp" if kind == "shared_library" else "app"
    assert "cc = $cxx" in _edge(_link_edges(build_dir), stem)


def test_c_only_targets_keep_the_c_driver(tmp_path):
    build_dir = _generate(
        tmp_path,
        TargetConfig(name="app", target_type="executable", sources=["main.c", "boot.S"]),
        TargetConfig(name="cxxapp", target_type="executable", sources=["main.cpp"]),
        TargetConfig(name="so", target_type="shared_library", sources=["so.c"]),
    )
    edges = _link_edges(build_dir)
    assert "cc = $cxx" not in _edge(edges, "app")
    assert "cc = $cxx" not in _edge(edges, "libso")


def test_cxx_static_library_is_followed_through_the_chain(tmp_path):
    build_dir = _generate(
        tmp_path,
        TargetConfig(name="cxxlib", target_type="static_library", sources=["f.cpp"]),
        TargetConfig(name="mid", target_type="static_library", sources=["m.c"],
                     depends=["cxxlib"]),
        TargetConfig(name="app", target_type="executable", sources=["main.c"],
                     depends=["mid"]),
    )
    assert "cc = $cxx" in _edge(_link_edges(build_dir), "app")


def _tools_available():
    if not (shutil.which("gcc") and shutil.which("g++") and shutil.which("ar")):
        return False
    try:
        return subprocess.run(
            ninja_command() + ["--version"], capture_output=True
        ).returncode == 0
    except OSError:
        return False


@pytest.mark.skipif(not _tools_available(), reason="needs gcc, g++, ar and ninja")
def test_c_program_using_a_cxx_static_library_builds_and_runs(tmp_path):
    (tmp_path / "f.cpp").write_text(CXX_LIB, encoding="utf-8")
    (tmp_path / "main.c").write_text(
        "int f(void);\nint main(void) { return f(); }\n", encoding="utf-8"
    )
    build_dir = _generate(
        tmp_path,
        TargetConfig(name="cxxlib", target_type="static_library", sources=["f.cpp"]),
        TargetConfig(name="app", target_type="executable", sources=["main.c"],
                     depends=["cxxlib"]),
    )
    built = subprocess.run(
        ninja_command() + ["-f", str(build_dir / "build.ninja")],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert built.returncode == 0, built.stdout + built.stderr
    app = executable_output_path(build_dir, "app")
    assert subprocess.run([str(app)]).returncode == 0
