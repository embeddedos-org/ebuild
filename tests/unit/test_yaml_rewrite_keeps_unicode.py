# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Commands that rewrite a project file must leave its text readable."""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli

TEXT = "Temperaturf\u00fchler \u6e29\u5ea6"


@pytest.mark.parametrize("filename, args", [
    ("build.yaml", ["add", "my-driver", "--force"]),
    ("eos.yaml", ["configure", "--board", "stm32f4"]),
])
def test_non_ascii_text_is_not_escaped(tmp_path, monkeypatch, filename, args):
    for name in ("build.yaml", "eos.yaml"):
        (tmp_path / name).write_text(
            f"name: app\nbackend: make\ndescription: {TEXT}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, args)

    assert result.exit_code == 0, (result.output, result.exception)
    rewritten = (tmp_path / filename).read_text(encoding="utf-8")
    assert "my-driver" in rewritten or "stm32f4" in rewritten
    assert f"description: {TEXT}\n" in rewritten
