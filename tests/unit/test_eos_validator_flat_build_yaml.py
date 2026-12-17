# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""EosConfigValidator must accept a build.yaml that names the project at the top.

load_config() reads the project name from a ``project:`` section or, in the
flat format the shipped examples use (examples/rtos_firmware/build.yaml,
core/eos/build.yaml), from a top-level ``name:``. The validator only looked
in ``project:``, so it failed every flat build.yaml with "Project name is
required" although ebuild builds it.
"""
from ebuild.core.config import load_config
from ebuild.eos_ai.eos_validator import EosConfigValidator

FLAT = (
    "name: rtos-firmware\n"
    "version: 1.0.0\n"
    "toolchain:\n"
    "  compiler: gcc\n"
    "targets:\n"
    "  - name: app\n"
    "    type: executable\n"
    "    sources: [main.c]\n"
)


def test_flat_build_yaml_with_a_name_is_valid(tmp_path):
    (tmp_path / "build.yaml").write_text(FLAT, encoding="utf-8")
    assert load_config(tmp_path / "build.yaml").name == "rtos-firmware"

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert [e for e in result.errors if e.file == "build.yaml"] == []


def test_build_yaml_without_any_name_is_still_an_error(tmp_path):
    (tmp_path / "build.yaml").write_text(FLAT.replace("name: rtos-firmware\n", ""), encoding="utf-8")

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert "project.name" in {e.field for e in result.errors if e.file == "build.yaml"}


def test_project_section_name_is_still_read(tmp_path):
    (tmp_path / "build.yaml").write_text(
        "project:\n  name: demo\ntoolchain:\n  compiler: gcc\n", encoding="utf-8"
    )

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert [e for e in result.errors if e.file == "build.yaml"] == []
