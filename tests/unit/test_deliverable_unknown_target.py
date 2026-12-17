# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A deliverable is never packaged for a target the SDK table does not know.

``get_target_info`` falls back to x86_64 for an unknown name. ``ebuild sdk``
treats that fallback as an error, but the packager took it silently: a typo
such as ``raspi`` (for ``raspi4``) produced ``eos-raspi-v1.0.0-deliverable.zip``
whose manifest.json and eos_product_config.h named x86_64 and
x86_64-linux-gnu, and nothing said the target was wrong.
"""

import pytest
from click.testing import CliRunner

from ebuild import deliverable_packager
from ebuild.cli.commands import cli


def _package(tmp_path, target):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    return deliverable_packager.package_deliverable(
        target, "1.0.0", str(tmp_path / "build"), str(tmp_path / "dist"),
        str(workspace))


def test_unknown_target_is_refused_before_anything_is_written(tmp_path):
    with pytest.raises(ValueError, match="raspi"):
        _package(tmp_path, "raspi")

    assert not (tmp_path / "dist").exists()


def test_known_target_still_packages(tmp_path):
    zpath = _package(tmp_path, "raspi4")

    assert zpath.endswith("eos-raspi4-v1.0.0-deliverable.zip")


def test_cli_reports_an_unknown_target_without_a_traceback(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()

    result = CliRunner().invoke(cli, [
        "package-deliverable", "--target", "raspi",
        "--build-dir", str(tmp_path / "build"),
        "--output", str(tmp_path / "dist"),
        "--workspace", str(workspace),
    ])

    assert result.exit_code == 1
    assert not isinstance(result.exception, ValueError)
    assert "raspi" in result.output
