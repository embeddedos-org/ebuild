# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Policy rules for "read" and "write" apply to connector workflow steps.

Every step was checked with the operation "exec", so a rule denying "write" on
a connector (the example in layers/eai/CODE_STRUCTURE.md) had no effect.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <string.h>
#include "eai_fw/eai_framework.h"

extern const eai_connector_ops_t eai_connector_can_ops;

/* argv: denied operation, step type (read or write) */
int main(int argc, char **argv) {
    static eai_fw_connector_mgr_t conns;
    static eai_workflow_t wf;
    eai_fw_policy_t policy;
    eai_fw_orchestrator_t orch;
    eai_policy_rule_t deny = { .subject = "*", .resource = "can",
        .operation = argv[1], .action = EAI_POLICY_DENY };

    eai_fw_policy_init(&policy);
    eai_fw_policy_add_rule(&policy, &deny);
    eai_fw_conn_mgr_init(&conns);
    eai_fw_conn_add(&conns, "can", &eai_connector_can_ops);
    eai_fw_conn_connect_all(&conns, NULL, 0);

    wf.name = "wf";
    wf.step_count = 1;
    wf.steps[0] = (eai_workflow_step_t){
        .type = strcmp(argv[2], "write") == 0 ? EAI_STEP_CONNECTOR_WRITE
                                              : EAI_STEP_CONNECTOR_READ,
        .name = "step", .target = "can",
        .params = { {"address", "0x10"}, {"data", "1"} }, .param_count = 2,
        .next_on_success = -1, .next_on_failure = -1 };
    eai_fw_orch_init(&orch, NULL, NULL, &conns, &policy);
    eai_fw_orch_load_workflow(&orch, &wf);
    puts(eai_status_str(eai_fw_orch_run(&orch)));
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("policy"), "eai", HARNESS)


@pytest.mark.parametrize("denied, step, expected", [
    ("write", "write", "ERR_PERMISSION"),
    ("read", "read", "ERR_PERMISSION"),
    ("write", "read", "OK"),
    ("read", "write", "OK"),
])
def test_a_rule_covers_the_operation_it_names(harness, denied, step, expected):
    assert run(harness, denied, step).stdout.strip() == expected
