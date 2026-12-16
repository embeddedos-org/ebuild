# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A blank or list-shaped ``cmake: defines:`` is not an AttributeError.

build.yaml's own ``targets[].defines`` is a list, so a list here is an easy
mistake, and a bare key is what is left after commenting out every entry.
Both ended `ebuild build` in a traceback from ``.items()``.
"""

from unittest.mock import patch

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli


def _build(tmp_path, monkeypatch, defines):
    (tmp_path / "CMakeLists.txt").write_text("", encoding="utf-8")
    (tmp_path / "build.yaml").write_text(
        f"project: {{name: demo}}\ncmake:\n  generator: Ninja\n  defines:{defines}\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    with patch("ebuild.build.dispatch.subprocess.run") as run:
        result = CliRunner().invoke(cli, ["build"])
    return result, [call[0][0] for call in run.call_args_list]


def test_a_blank_key_means_no_defines(tmp_path, monkeypatch):
    result, commands = _build(tmp_path, monkeypatch, "")
    assert result.exit_code == 0, result.output
    assert not [arg for arg in commands[0] if str(arg).startswith("-D")]


@pytest.mark.parametrize("defines", [" [BUILD_TESTS=OFF]", " BUILD_TESTS=OFF"])
def test_another_shape_is_a_configuration_error(tmp_path, monkeypatch, defines):
    result, commands = _build(tmp_path, monkeypatch, defines)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), result.exception
    assert "'defines' for the cmake backend must be a mapping" in result.output
    assert commands == []


def test_a_mapping_still_reaches_cmake(tmp_path, monkeypatch):
    result, commands = _build(tmp_path, monkeypatch, " {BUILD_TESTS: 'OFF'}")
    assert result.exit_code == 0, result.output
    assert "-DBUILD_TESTS=OFF" in commands[0]
