# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""YAML turns ``name: 1`` into an int and ``name: [a]`` into a list."""

import pytest

from ebuild.core.config import ConfigError, load_config


def load(tmp_path, text):
    path = tmp_path / "build.yaml"
    path.write_text(text, encoding="utf-8")
    return load_config(path)


@pytest.mark.parametrize("name", ["1", "1.5", "true", "[app]", "{a: b}"])
def test_non_string_target_name_is_a_config_error(tmp_path, name):
    with pytest.raises(ConfigError, match="Target name must be a string"):
        load(tmp_path, f"name: app\ntargets:\n"
                       f"  - {{name: {name}, type: executable, sources: [a.c]}}\n")


@pytest.mark.parametrize("name", ["1", "[zlib]"])
def test_non_string_package_name_is_a_config_error(tmp_path, name):
    with pytest.raises(ConfigError, match="Package name must be a string"):
        load(tmp_path, f"name: app\npackages:\n  - {{name: {name}}}\n")


def test_quoted_number_is_a_valid_name(tmp_path):
    config = load(tmp_path, "name: app\ntargets:\n"
                            "  - {name: '1', type: executable, sources: [a.c]}\n")
    assert config.target_names() == ["1"]


@pytest.mark.parametrize("text", [
    "name: app\ntargets:\n  - {type: executable, sources: [a.c]}\n",
    "name: app\ntargets:\n  - {name: , type: executable, sources: [a.c]}\n",
    "name: app\npackages:\n  - {version: '1'}\n",
])
def test_missing_name_keeps_its_own_message(tmp_path, text):
    with pytest.raises(ConfigError, match="must have a 'name' field"):
        load(tmp_path, text)


def test_empty_backend_key_means_auto(tmp_path):
    assert load(tmp_path, "name: app\nbackend:\n").backend == "auto"


def test_non_string_backend_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="'backend' must be a string"):
        load(tmp_path, "name: app\nbackend: [cmake]\n")
