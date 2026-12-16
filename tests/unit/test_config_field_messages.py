# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The exact message for each list or mapping field that has the wrong type."""

import pytest

from ebuild.core.config import ConfigError, load_config

TARGET_LISTS = ("sources", "includes", "cflags", "ldflags", "defines", "depends", "uses")


def load(tmp_path, text):
    path = tmp_path / "build.yaml"
    path.write_text("name: app\n" + text, encoding="utf-8")
    return load_config(path)


def message(tmp_path, text):
    with pytest.raises(ConfigError) as caught:
        load(tmp_path, text)
    return str(caught.value)


def target(fields):
    return f"targets:\n  - {{name: t, type: executable, {fields}}}\n"


@pytest.mark.parametrize("field", TARGET_LISTS)
@pytest.mark.parametrize("value, problem", [
    ("a.c", "must be a list."),
    ("", "must be a list."),
    ("[1]", "must contain only strings."),
])
def test_target_list_field(tmp_path, field, value, problem):
    assert message(tmp_path, target(f"{field}: {value}")) == (
        f"Target 't' field '{field}' {problem}")


def test_unnamed_target_is_labelled(tmp_path):
    text = "targets:\n  - {type: executable, sources: a.c}\n"
    assert message(tmp_path, text) == "Target '<unnamed>' field 'sources' must be a list."


def test_the_first_bad_field_is_the_one_reported(tmp_path):
    assert "'cflags'" in message(tmp_path, target("uses: 1, cflags: 1, sources: [a.c]"))


@pytest.mark.parametrize("field", ["extra_cflags", "extra_ldflags"])
@pytest.mark.parametrize("value, problem", [
    ("-O2", "must be a list."), ("[1]", "must contain only strings."),
])
def test_toolchain_list_field(tmp_path, field, value, problem):
    assert message(tmp_path, f"toolchain: {{{field}: {value}}}\n") == (
        f"'toolchain.{field}' {problem}")


@pytest.mark.parametrize("section", ["system", "flash"])
def test_optional_section(tmp_path, section):
    attribute = f"{section}_config"
    assert message(tmp_path, f"{section}: [a]\n") == f"'{section}' must be a mapping."
    assert getattr(load(tmp_path, f"{section}:\n"), attribute) == {}
    assert getattr(load(tmp_path, ""), attribute) == {}
    assert getattr(load(tmp_path, f"{section}: {{a: 1}}\n"), attribute) == {"a": 1}


def test_target_fields_reach_the_config(tmp_path):
    fields = ", ".join(f"{name}: [{name}-value]" for name in TARGET_LISTS if name != "depends")
    (parsed,) = load(tmp_path, target(fields)).targets
    for name in TARGET_LISTS:
        assert getattr(parsed, name) == ([] if name == "depends" else [f"{name}-value"])
