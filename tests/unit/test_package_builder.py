# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests for ebuild.packages.builder.PackageBuilder.

These drive the public ``build()`` entry point against a real on-disk
``PackageCache``. Only ``subprocess.run`` — the process boundary — is faked,
so the tests observe the commands, working directories and environment each
build system receives, and what the cache records afterwards.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

import ebuild.packages.builder as builder_mod
from ebuild.packages.builder import BuildError, PackageBuilder
from ebuild.packages.cache import PackageCache
from ebuild.packages.recipe import PackageRecipe


class _FakeRun:
    def __init__(self, *codes):
        self.codes = list(codes)
        self.calls = []

    def __call__(self, cmd, cwd=None, env=None, **kwargs):
        self.calls.append(SimpleNamespace(cmd=list(cmd), cwd=cwd, env=env))
        code = self.codes.pop(0) if self.codes else 0
        return SimpleNamespace(returncode=code)

    @property
    def cmds(self):
        return [c.cmd for c in self.calls]


@pytest.fixture
def fake_run(monkeypatch):
    def install(*codes):
        runner = _FakeRun(*codes)
        monkeypatch.setattr(builder_mod.subprocess, "run", runner)
        return runner

    return install


def _recipe(build_system="cmake", **kw):
    return PackageRecipe(
        name="demo",
        version="1.2.3",
        url="https://example.com/demo-1.2.3.tar.gz",
        checksum="a" * 64,
        build_system=build_system,
        **kw,
    )


def _extracted(cache: PackageCache, recipe: PackageRecipe, *subdirs: str) -> Path:
    cache.ensure_dirs(recipe)
    for d in subdirs:
        (cache.src_dir(recipe) / d).mkdir()
    return cache.src_dir(recipe)


@pytest.fixture
def cache(tmp_path):
    return PackageCache(tmp_path / "packages")


# ── caching ─────────────────────────────────────────────────────────


def test_cached_package_is_not_rebuilt(cache, fake_run):
    recipe = _recipe()
    cache.ensure_dirs(recipe)
    cache.mark_built(recipe)
    runner = fake_run()

    out = PackageBuilder(cache, jobs=1).build(recipe)

    assert out == cache.install_dir(recipe)
    assert runner.calls == []


def test_successful_build_marks_cache_so_second_build_is_skipped(cache, fake_run):
    recipe = _recipe()
    _extracted(cache, recipe)
    runner = fake_run()
    builder = PackageBuilder(cache, jobs=1)

    builder.build(recipe)
    n_first = len(runner.calls)
    builder.build(recipe)

    assert n_first == 3
    assert len(runner.calls) == n_first
    assert cache.is_built(recipe)


def test_failed_build_is_not_cached_and_is_retried(cache, fake_run):
    """Regression guard: a failed step must never leave a .built marker.

    Otherwise the next ``ebuild install`` would silently reuse a half-built
    install prefix.
    """
    recipe = _recipe()
    _extracted(cache, recipe)
    runner = fake_run(0, 1)  # configure ok, build fails

    with pytest.raises(BuildError) as excinfo:
        PackageBuilder(cache, jobs=1).build(recipe)

    assert not cache.is_built(recipe)
    assert len(runner.calls) == 2  # install never attempted
    msg = str(excinfo.value)
    assert "cmake build" in msg and "Exit code: 1" in msg
    assert str(cache.log_file(recipe)) in msg

    # Both queued exit codes are consumed, so every later step returns 0.
    PackageBuilder(cache, jobs=1).build(recipe)
    assert cache.is_built(recipe)


@pytest.mark.parametrize("build_system", ["custom", "scons"])
def test_unsupported_build_system_raises_and_is_not_cached(cache, fake_run, build_system):
    recipe = _recipe(build_system=build_system)
    _extracted(cache, recipe)
    runner = fake_run()

    with pytest.raises(BuildError, match=f"Unsupported build system: {build_system}"):
        PackageBuilder(cache, jobs=1).build(recipe)

    assert runner.calls == []
    assert not cache.is_built(recipe)


# ── source-root detection ───────────────────────────────────────────


def test_single_top_level_directory_is_used_as_source_root(cache, fake_run):
    recipe = _recipe()
    src = _extracted(cache, recipe, "demo-1.2.3")
    runner = fake_run()

    PackageBuilder(cache, jobs=1).build(recipe)

    assert runner.cmds[0][2] == str(src / "demo-1.2.3")


@pytest.mark.parametrize("subdirs", [(), ("a", "b")])
def test_flat_or_multi_directory_archive_uses_src_dir(cache, fake_run, subdirs):
    recipe = _recipe()
    src = _extracted(cache, recipe, *subdirs)
    (src / "CMakeLists.txt").write_text("", encoding="utf-8")
    runner = fake_run()

    PackageBuilder(cache, jobs=1).build(recipe)

    assert runner.cmds[0][2] == str(src)


# ── per-build-system commands ───────────────────────────────────────


def test_cmake_commands_include_prefix_jobs_and_recipe_args(cache, fake_run):
    recipe = _recipe(
        configure_args=["-DFOO=ON"], build_args=["--target", "lib"], install_args=["--strip"]
    )
    src = _extracted(cache, recipe)
    runner = fake_run()

    PackageBuilder(cache, jobs=3).build(recipe)

    bdir, idir = str(cache.build_dir(recipe)), cache.install_dir(recipe)
    assert runner.cmds == [
        ["cmake", "-S", str(src), "-B", bdir, f"-DCMAKE_INSTALL_PREFIX={idir}",
         "-DCMAKE_BUILD_TYPE=Release", "-DFOO=ON"],
        ["cmake", "--build", bdir, "--parallel", "3", "--target", "lib"],
        ["cmake", "--install", bdir, "--strip"],
    ]
    assert all(c.cwd == bdir for c in runner.calls)


def test_make_builds_in_source_tree_with_prefix(cache, fake_run):
    recipe = _recipe("make", build_args=["CC=cc"], install_args=["DESTDIR=/x"])
    src = _extracted(cache, recipe)
    runner = fake_run()

    PackageBuilder(cache, jobs=2).build(recipe)

    idir = cache.install_dir(recipe)
    assert runner.cmds == [
        ["make", "-j2", f"PREFIX={idir}", "CC=cc"],
        ["make", "install", f"PREFIX={idir}", "DESTDIR=/x"],
    ]
    assert all(c.cwd == str(src) for c in runner.calls)


def test_meson_setup_compile_install(cache, fake_run):
    recipe = _recipe("meson", configure_args=["-Dtests=false"])
    src = _extracted(cache, recipe)
    runner = fake_run()

    PackageBuilder(cache, jobs=4).build(recipe)

    bdir, idir = str(cache.build_dir(recipe)), cache.install_dir(recipe)
    assert runner.cmds == [
        ["meson", "setup", bdir, str(src), f"--prefix={idir}", "--buildtype=release",
         "-Dtests=false"],
        ["meson", "compile", "-C", bdir, "-j4"],
        ["meson", "install", "-C", bdir],
    ]


def test_autoconf_with_configure_script_skips_autogen(cache, fake_run):
    recipe = _recipe("autoconf", configure_args=["--disable-shared"])
    src = _extracted(cache, recipe)
    (src / "configure").write_text("", encoding="utf-8")
    (src / "autogen.sh").write_text("", encoding="utf-8")
    runner = fake_run()

    PackageBuilder(cache, jobs=1).build(recipe)

    idir = cache.install_dir(recipe)
    assert runner.cmds == [
        [str(src / "configure"), f"--prefix={idir}", "--disable-shared"],
        ["make", "-j1"],
        ["make", "install"],
    ]


def test_autoconf_runs_autogen_when_configure_is_missing(cache, fake_run, monkeypatch):
    recipe = _recipe("autoconf")
    src = _extracted(cache, recipe)
    (src / "autogen.sh").write_text("", encoding="utf-8")
    runner = fake_run()

    def autogen_creates_configure(cmd, **kwargs):
        if cmd == ["sh", "autogen.sh"]:
            (src / "configure").write_text("", encoding="utf-8")
        return runner(cmd, **kwargs)

    monkeypatch.setattr(builder_mod.subprocess, "run", autogen_creates_configure)

    PackageBuilder(cache, jobs=1).build(recipe)

    assert runner.calls[0].cmd == ["sh", "autogen.sh"]
    assert runner.calls[0].cwd == str(src)
    assert runner.cmds[1][0] == str(src / "configure")


def test_autoconf_without_configure_or_autogen_raises_build_error(cache, fake_run):
    """Regression: a missing ./configure escaped as a raw FileNotFoundError.

    The CLI printed that bare (on Windows "[WinError 2] The system cannot
    find the file specified"), not saying that configure was what was missing.
    """
    recipe = _recipe("autoconf")
    src = _extracted(cache, recipe)
    runner = fake_run()

    with pytest.raises(BuildError, match="no 'configure' script") as excinfo:
        PackageBuilder(cache, jobs=1).build(recipe)

    assert "no 'autogen.sh'" in str(excinfo.value)
    assert str(src) in str(excinfo.value)
    assert runner.calls == []
    assert not cache.is_built(recipe)


def test_autoconf_autogen_that_creates_no_configure_raises_build_error(cache, fake_run):
    recipe = _recipe("autoconf")
    src = _extracted(cache, recipe)
    (src / "autogen.sh").write_text("", encoding="utf-8")
    runner = fake_run()

    with pytest.raises(BuildError, match="autogen.sh ran but did not create one"):
        PackageBuilder(cache, jobs=1).build(recipe)

    assert runner.cmds == [["sh", "autogen.sh"]]
    assert not cache.is_built(recipe)


@pytest.mark.parametrize(
    "error", [FileNotFoundError(2, "No such file or directory"), PermissionError(13, "Permission denied")]
)
def test_build_tool_that_cannot_start_raises_build_error(cache, monkeypatch, error):
    """Regression: a missing or non-executable tool escaped _run() as OSError.

    The CLI printed only the OS text (on Windows "[WinError 2] The system
    cannot find the file specified"), without naming the tool.
    """
    recipe = _recipe("meson")
    _extracted(cache, recipe)

    def cannot_start(cmd, **kwargs):
        raise error

    monkeypatch.setattr(builder_mod.subprocess, "run", cannot_start)

    with pytest.raises(BuildError) as excinfo:
        PackageBuilder(cache, jobs=1).build(recipe)

    msg = str(excinfo.value)
    assert "step 'meson setup'" in msg
    assert "cannot run 'meson'" in msg
    assert error.strerror in msg
    assert "installed and on PATH" in msg
    assert isinstance(excinfo.value.__cause__, OSError)
    assert not cache.is_built(recipe)
    assert "\nmeson setup\n" in cache.log_file(recipe).read_text(encoding="utf-8")


def test_build_tool_missing_from_path_with_real_process_launch(cache, monkeypatch, tmp_path):
    """No fake: the real OS lookup fails because PATH holds no tools."""
    empty = tmp_path / "empty-path"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    recipe = _recipe("cmake")
    _extracted(cache, recipe)

    with pytest.raises(BuildError, match="cannot run 'cmake'"):
        PackageBuilder(cache, jobs=1).build(recipe)

    assert not cache.is_built(recipe)


def test_every_step_is_recorded_in_the_build_log(cache, fake_run):
    recipe = _recipe("meson")
    _extracted(cache, recipe)
    fake_run()

    PackageBuilder(cache, jobs=1).build(recipe)

    log = cache.log_file(recipe).read_text(encoding="utf-8")
    for step in ("meson setup", "meson compile", "meson install"):
        assert f"\n{step}\n" in log
    assert "$ meson compile" in log


# ── environment ─────────────────────────────────────────────────────


def test_env_inherits_host_and_applies_toolchain_overrides(cache, fake_run, monkeypatch):
    monkeypatch.setenv("EBUILD_TEST_HOST", "host")
    monkeypatch.setenv("CC", "host-cc")
    recipe = _recipe()
    _extracted(cache, recipe)
    runner = fake_run()

    PackageBuilder(cache, toolchain_env={"CC": "arm-none-eabi-gcc"}, jobs=1).build(recipe)

    env = runner.calls[0].env
    assert env["EBUILD_TEST_HOST"] == "host"
    assert env["CC"] == "arm-none-eabi-gcc"


def test_env_without_deps_leaves_search_paths_alone(cache, fake_run, monkeypatch):
    monkeypatch.setenv("CMAKE_PREFIX_PATH", "/opt/sdk")
    monkeypatch.delenv("CFLAGS", raising=False)
    recipe = _recipe()
    _extracted(cache, recipe)
    runner = fake_run()

    PackageBuilder(cache, jobs=1).build(recipe)

    env = runner.calls[0].env
    assert env["CMAKE_PREFIX_PATH"] == "/opt/sdk"
    assert "CFLAGS" not in env


def test_env_prepends_dependency_prefixes_and_flags(cache, fake_run, monkeypatch, tmp_path):
    monkeypatch.setenv("CMAKE_PREFIX_PATH", "/opt/sdk")
    monkeypatch.delenv("PKG_CONFIG_PATH", raising=False)
    monkeypatch.setenv("CFLAGS", "-O2")
    monkeypatch.delenv("LDFLAGS", raising=False)
    dep_a, dep_b = tmp_path / "zlib" / "install", tmp_path / "lwip" / "install"
    recipe = _recipe()
    _extracted(cache, recipe)
    runner = fake_run()

    PackageBuilder(cache, jobs=1).build(recipe, dep_install_dirs=[dep_a, dep_b])

    env = runner.calls[0].env
    sep = ";" if os.name == "nt" else ":"
    assert env["CMAKE_PREFIX_PATH"] == sep.join([str(dep_a), str(dep_b), "/opt/sdk"])
    assert env["PKG_CONFIG_PATH"] == sep.join(
        [str(dep_a / "lib" / "pkgconfig"), str(dep_b / "lib" / "pkgconfig")]
    )
    assert env["CFLAGS"] == f"-O2 -I{dep_a / 'include'} -I{dep_b / 'include'}"
    assert env["LDFLAGS"] == f"-L{dep_a / 'lib'} -L{dep_b / 'lib'}"


def test_jobs_default_to_cpu_count(cache, monkeypatch):
    monkeypatch.setattr(builder_mod.os, "cpu_count", lambda: 6)
    assert PackageBuilder(cache).jobs == 6

    monkeypatch.setattr(builder_mod.os, "cpu_count", lambda: None)
    assert PackageBuilder(cache).jobs == 4
