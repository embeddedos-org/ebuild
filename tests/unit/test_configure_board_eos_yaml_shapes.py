# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``configure --board`` against an eos.yaml that is valid YAML but not the expected shape."""

import pytest
import yaml
from click.testing import CliRunner

from ebuild.cli.commands import cli

BUILD_YAML = "name: app\nbackend: make\n"


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "build.yaml").write_text(BUILD_YAML, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def configure(project, eos_yaml):
    (project / "eos.yaml").write_text(eos_yaml, encoding="utf-8")
    return CliRunner().invoke(cli, ["configure", "--board", "stm32f4"])


def test_empty_system_section_records_the_board(project):
    result = configure(project, "project: app\nsystem:\n")

    assert result.exit_code == 0, (result.output, result.exception)
    data = yaml.safe_load((project / "eos.yaml").read_text(encoding="utf-8"))
    assert data == {"project": "app", "system": {"board": "stm32f4"}}


@pytest.mark.parametrize("content, message", [
    ("- a\n- b\n", "eos.yaml must be a YAML mapping, got list"),
    ("system: rtos\n", "'system' in eos.yaml must be a mapping, got str"),
])
def test_wrong_shape_is_reported_and_left_alone(project, content, message):
    result = configure(project, content)

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert message in result.output
    assert (project / "eos.yaml").read_text(encoding="utf-8") == content
