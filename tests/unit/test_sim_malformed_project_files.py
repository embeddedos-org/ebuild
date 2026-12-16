# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild sim`` reads eos.yaml and build.yaml itself; a bad one is a message, not a traceback."""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli
from ebuild.cli.golden_path import _application, _project_board


@pytest.mark.parametrize("content, message", [
    ("system: [unclosed\n", "eos.yaml is not valid YAML"),
    ("- a\n", "eos.yaml must be a YAML mapping, got list"),
    ("system: rtos\n", "eos.yaml must be a mapping, got str"),
])
def test_malformed_eos_yaml_is_reported(tmp_path, monkeypatch, content, message):
    (tmp_path / "eos.yaml").write_text(content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["sim"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert message in result.output


@pytest.mark.parametrize("content, message", [
    ("targets: [unclosed\n", "build.yaml is not valid YAML"),
    ("- a\n", "build.yaml must be a YAML mapping, got list"),
    ("targets: {app: {}}\n", "build.yaml must be a list of mappings"),
    ("targets: [app]\n", "build.yaml must be a list of mappings"),
])
def test_malformed_build_yaml_is_reported(tmp_path, monkeypatch, content, message):
    (tmp_path / "build.yaml").write_text(content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["sim", "--platform", "stm32f4"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert message in result.output


def test_well_formed_project_files_are_read_as_before(tmp_path):
    (tmp_path / "main.c").write_text("int main(void){return 0;}", encoding="utf-8")
    (tmp_path / "eos.yaml").write_text("system: {board: stm32f4}\n", encoding="utf-8")
    (tmp_path / "build.yaml").write_text(
        "targets:\n  - {name: app, type: executable, sources: [main.c]}\n",
        encoding="utf-8")

    assert _project_board(tmp_path) == "stm32f4"
    assert _application(tmp_path, "build.yaml")["sources"] == [tmp_path / "main.c"]
