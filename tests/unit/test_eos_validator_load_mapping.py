# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""EosConfigValidator reports unreadable or non-mapping configs per file.

Pins the exact findings for board.yaml, boot.yaml and build.yaml when the
file does not parse or does not hold a YAML mapping, so the shared loader
keeps attributing each error to the right file with the same wording.
"""
import pytest
import yaml

from ebuild.eos_ai.eos_validator import EosConfigValidator

FILES = ("board.yaml", "boot.yaml", "build.yaml")


def _write_all(config_dir, text):
    for name in FILES:
        (config_dir / name).write_text(text, encoding="utf-8")


def test_non_mapping_configs_report_one_error_each(tmp_path):
    _write_all(tmp_path, "- just\n- a list\n")

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert not result.valid
    assert [(e.file, e.field, e.message, e.severity) for e in result.errors] == [
        (name, "", "Invalid format: expected YAML mapping", "error")
        for name in FILES
    ]
    assert result.warnings == []


def test_unparseable_configs_report_parse_error_each(tmp_path):
    _write_all(tmp_path, "key: [unclosed\n")

    result = EosConfigValidator().validate_all(str(tmp_path))

    assert not result.valid
    assert [(e.file, e.field, e.severity) for e in result.errors] == [
        (name, "", "error") for name in FILES
    ]
    with pytest.raises(yaml.YAMLError) as exc:
        yaml.safe_load("key: [unclosed\n")
    assert {e.message for e in result.errors} == {f"Parse error: {exc.value}"}
    assert result.warnings == []


@pytest.mark.parametrize("method, name", [
    ("validate_board", "board.yaml"),
    ("validate_boot", "boot.yaml"),
])
def test_single_file_validators_stop_after_non_mapping(tmp_path, method, name):
    path = tmp_path / name
    path.write_text("plain scalar\n", encoding="utf-8")

    result = getattr(EosConfigValidator(), method)(str(path))

    assert [(e.file, e.field, e.message) for e in result.errors] == [
        (name, "", "Invalid format: expected YAML mapping"),
    ]
    assert result.warnings == []
