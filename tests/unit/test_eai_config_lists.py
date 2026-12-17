# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A config file's lists end up in the list they are written under.

Every "- item" line was added to the tools, so the shipped profiles had their
runtimes and connectors listed as tools, and no connectors at all.
"""

import pytest
import yaml

from tests.ai_layers_c import LAYERS, build, needs_c_compiler, run

pytestmark = needs_c_compiler

PROFILES = sorted((LAYERS / "eai" / "profiles").glob("*/profile.yaml"))

HARNESS = r"""
#include <stdio.h>
#include "eai/config.h"

static void show(const char *name, const char **items, int count) {
    printf("%s:", name);
    for (int i = 0; i < count; i++) printf(" %s", items[i]);
    printf("\n");
}

int main(int argc, char **argv) {
    eai_config_t cfg;
    eai_config_init(&cfg);
    if (eai_config_load_file(&cfg, argv[1]) != EAI_OK) return 1;
    show("tools", cfg.tools, cfg.tool_count);
    show("connectors", cfg.connectors, cfg.connector_count);
    show("providers", cfg.runtime_multi.providers, cfg.runtime_multi.provider_count);
    return 0;
}
"""


@pytest.fixture(scope="module")
def load(tmp_path_factory):
    binary = build(tmp_path_factory.mktemp("config"), "eai", HARNESS)

    def load(path):
        lines = run(binary, path).stdout.splitlines()
        return {name: items.split() for name, items in
                (line.split(":", 1) for line in lines)}
    return load


def test_there_are_profiles_to_check():
    assert PROFILES


@pytest.mark.parametrize("profile", PROFILES, ids=lambda path: path.parent.name)
def test_a_shipped_profile_is_read_like_yaml(load, profile):
    expected = yaml.safe_load(profile.read_text(encoding="utf-8"))["ai"]
    assert load(profile) == {
        "tools": expected["tools"],
        "connectors": expected["connectors"],
        "providers": expected["runtime"].get("providers", []),
    }


def test_items_of_an_unknown_list_are_not_tools(load, tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "tools:\n  - http.get\n\n  # more\n  - mqtt.publish\n"
        "labels:\n  - factory\n")
    assert load(config) == {"tools": ["http.get", "mqtt.publish"],
                            "connectors": [], "providers": []}
