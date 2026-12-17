# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`default_deny = true` in an ENI config file denies actions without a rule.

The key was stored in a field nothing reads, so the policy stayed allow-all.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include "eni_min/service.h"
#include "eni_fw/service.h"

static eni_status_t no_event(eni_provider_t *p, eni_event_t *ev) {
    return ENI_ERR_TIMEOUT;
}
static const eni_provider_ops_t ops = { .name = "fake", .poll = no_event };

static void show(const char *name, const eni_policy_engine_t *policy) {
    printf("%s listed=%d other=%d\n", name,
           eni_policy_evaluate(policy, "listed") == ENI_POLICY_ALLOW,
           eni_policy_evaluate(policy, "other") == ENI_POLICY_ALLOW);
}

int main(int argc, char **argv) {
    static eni_min_service_t min;
    static eni_fw_service_t fw;
    eni_config_t cfg;
    if (eni_config_load_file(&cfg, argv[1]) != ENI_OK) return 1;
    cfg.policy.allow[0] = "listed";
    cfg.policy.allow_count = 1;
    eni_min_service_init(&min, &cfg, &ops);
    eni_fw_service_init(&fw, &cfg);
    show("min", &min.policy);
    show("fw", &fw.policy);
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("deny"), "eni", HARNESS)


@pytest.mark.parametrize("config, other", [
    ("default_deny = true\n", 0),
    ("default_deny = false\n", 1),
    ("variant = min\n", 1),
])
def test_actions_without_a_rule(harness, tmp_path, config, other):
    path = tmp_path / "eni.conf"
    path.write_text(config)
    assert run(harness, path).stdout.splitlines() == [
        f"min listed=1 other={other}", f"fw listed=1 other={other}"]
