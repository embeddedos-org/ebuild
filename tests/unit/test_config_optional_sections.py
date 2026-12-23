# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Characterisation tests for load_config's optional mapping sections and
dependency-name resolution."""

import pytest
import yaml

from ebuild.core.config import ConfigError, load_config


def _write(tmp_path, data):
    path = tmp_path / "build.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("section", ["system", "flash"])
def test_blank_section_is_an_empty_mapping(tmp_path, section):
    """A blank section (YAML null) reads the same as an absent one."""
    config = load_config(_write(tmp_path, {"name": "demo", section: None}))

    assert getattr(config, f"{section}_config") == {}


@pytest.mark.parametrize("section", ["system", "flash"])
def test_non_mapping_section_error_names_the_section(tmp_path, section):
    with pytest.raises(ConfigError, match=rf"^'{section}' must be a mapping\.$"):
        load_config(_write(tmp_path, {"name": "demo", section: ["invalid"]}))


def test_every_target_can_be_a_dependency(tmp_path):
    """Dependency names resolve against every target, first and last."""
    targets = [
        {"name": "first", "type": "static_library", "sources": ["a.c"]},
        {"name": "app", "type": "executable", "sources": ["m.c"], "depends": ["first", "last"]},
        {"name": "last", "type": "static_library", "sources": ["z.c"]},
    ]
    config = load_config(_write(tmp_path, {"name": "demo", "targets": targets}))

    assert [t.depends for t in config.targets] == [[], ["first", "last"], []]
