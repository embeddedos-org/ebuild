# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``_first_efwtool`` walks the build tree once and still picks the same tool.

It used to call ``rglob`` once per name, which walks the whole CMake build
tree twice. The lookup now lists the directories once; these tests pin that
the choice it makes is the one the two-walk search made: a bare ``efwtool``
anywhere before any ``efwtool.exe``, the first in sorted path order, and only
a file that can be executed.
"""

import os
import sys

import pytest

from ebuild.build.firmware_image import _first_efwtool


def _two_walk_search(build_dir):
    """The search as it was written before, kept as the reference."""
    for name in ("efwtool", "efwtool.exe"):
        for candidate in sorted(build_dir.rglob(name)):
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate
    return None


def _touch(path, executable=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    os.chmod(path, 0o755 if executable else 0o644)
    return path


def test_a_missing_build_dir_finds_nothing(tmp_path):
    assert _first_efwtool(tmp_path / "absent") is None


def test_an_empty_build_tree_finds_nothing(tmp_path):
    assert _first_efwtool(tmp_path) is None
    assert _two_walk_search(tmp_path) is None


def test_a_bare_efwtool_wins_over_an_exe_anywhere(tmp_path):
    _touch(tmp_path / "a" / "efwtool.exe")
    bare = _touch(tmp_path / "z" / "deep" / "efwtool")

    assert _first_efwtool(tmp_path) == bare == _two_walk_search(tmp_path)


def test_the_first_in_sorted_order_wins(tmp_path):
    _touch(tmp_path / "tools" / "Release" / "efwtool.exe")
    first = _touch(tmp_path / "tools" / "Debug" / "efwtool.exe")
    _touch(tmp_path / "tools" / "efwtool.exe")

    found = _first_efwtool(tmp_path)
    assert found == first == _two_walk_search(tmp_path)
    assert str(found) == str(_two_walk_search(tmp_path))


def test_a_tool_at_the_root_of_the_build_dir_is_found(tmp_path):
    tool = _touch(tmp_path / "efwtool")

    assert _first_efwtool(tmp_path) == tool == _two_walk_search(tmp_path)


def test_a_directory_named_efwtool_is_not_the_tool(tmp_path):
    (tmp_path / "a" / "efwtool").mkdir(parents=True)
    tool = _touch(tmp_path / "b" / "efwtool.exe")

    assert _first_efwtool(tmp_path) == tool == _two_walk_search(tmp_path)


@pytest.mark.skipif(sys.platform == "win32",
                    reason="Windows has no execute permission bit")
def test_a_file_that_cannot_run_is_skipped(tmp_path):
    _touch(tmp_path / "a" / "efwtool", executable=False)
    tool = _touch(tmp_path / "b" / "efwtool")

    assert _first_efwtool(tmp_path) == tool == _two_walk_search(tmp_path)
