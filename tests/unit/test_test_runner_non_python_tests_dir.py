# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A ``tests/`` directory does not make a project a Python project.

It is Cargo's standard place for integration tests, and common in C projects
driven by Make or Meson.
"""

import pytest

from ebuild.cli.commands import _resolve_test_runner


def resolve(project):
    runner = _resolve_test_runner(project, project / "_build", None)
    return runner[0] if runner else None


def test_cargo_project_with_integration_tests(tmp_path):
    (tmp_path / "Cargo.toml").write_text("[package]\nname = 'x'\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "api.rs").write_text("#[test] fn a() {}\n", encoding="utf-8")
    assert resolve(tmp_path) == "cargo test"


def test_make_project_with_c_tests(tmp_path):
    (tmp_path / "Makefile").write_text("test:\n\t./run\n", encoding="utf-8")
    (tmp_path / "test").mkdir()
    (tmp_path / "test" / "run.c").write_text("int main(void){return 0;}", encoding="utf-8")
    assert resolve(tmp_path) == "make test"


def test_meson_project_with_c_tests(tmp_path):
    (tmp_path / "_build" / "meson-info").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "t.c").write_text("int main(void){return 0;}", encoding="utf-8")
    assert resolve(tmp_path) == "meson test"


@pytest.mark.parametrize("test_file", ["tests/test_api.py", "tests/unit/test_api.py"])
def test_python_tests_still_win_over_cargo(tmp_path, test_file):
    (tmp_path / "Cargo.toml").write_text("[package]\nname = 'x'\n", encoding="utf-8")
    path = tmp_path / test_file
    path.parent.mkdir(parents=True)
    path.write_text("def test_a(): pass\n", encoding="utf-8")
    assert resolve(tmp_path) == "pytest"


def test_bare_tests_dir_still_selects_pytest(tmp_path):
    (tmp_path / "tests").mkdir()
    assert resolve(tmp_path) == "pytest"
