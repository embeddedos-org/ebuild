# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``.ebuild/models.json`` is a project file: the path in it must work on any OS."""

import json
import os

from click.testing import CliRunner

from ebuild.cli.commands import cli


def test_source_path_is_recorded_with_forward_slashes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    model = tmp_path / "models" / "net.tflite"
    model.parent.mkdir()
    model.write_bytes(b"model")
    (tmp_path / "calib.bin").write_bytes(b"calibration")

    result = CliRunner().invoke(cli, [
        "model", "register", "--file", os.path.join("models", "net.tflite"),
        "--target", "cmsis-nn", "--calibration", "calib.bin",
    ])
    assert result.exit_code == 0, (result.output, result.exception)

    registry = json.loads(
        (tmp_path / ".ebuild" / "models.json").read_text(encoding="utf-8"))
    assert registry["net"]["source_path"] == "models/net.tflite"

    result = CliRunner().invoke(cli, ["model", "verify", "--name", "net"])
    assert result.exit_code == 0, (result.output, result.exception)
