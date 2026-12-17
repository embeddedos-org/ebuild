# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""ENI does not run a tool whose policy rule asks for a confirmation.

The verdict was logged and the tool ran anyway, although nothing had confirmed
the action.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <string.h>
#include "eni_min/tool_bridge.h"
#include "eni_fw/orchestrator.h"

static eni_status_t tool(const eni_tool_call_t *c, eni_tool_result_t *r) {
    printf("ran ");
    return ENI_OK;
}

/* argv: min or fw, verdict (allow, deny or confirm) */
int main(int argc, char **argv) {
    static eni_min_tool_bridge_t bridge;
    static eni_fw_orchestrator_t orch;
    static eni_tool_result_t result;
    static eni_event_t ev;
    eni_policy_engine_t policy;
    eni_tool_entry_t entry = {"unlock", "", tool};
    eni_tool_call_t call = { .tool = "unlock" };
    eni_policy_verdict_t verdict =
        strcmp(argv[2], "allow") == 0 ? ENI_POLICY_ALLOW :
        strcmp(argv[2], "deny") == 0  ? ENI_POLICY_DENY : ENI_POLICY_CONFIRM;
    eni_status_t st;

    eni_event_init(&ev, ENI_EVENT_INTENT, "test");
    eni_policy_init(&policy);
    eni_policy_add_rule(&policy, "unlock", verdict, ENI_ACTION_CONTROLLED);
    if (strcmp(argv[1], "min") == 0) {
        eni_min_tool_bridge_init(&bridge, &policy);
        eni_min_tool_bridge_register(&bridge, &entry);
        st = eni_min_tool_bridge_exec(&bridge, &call, &result);
    } else {
        eni_fw_orchestrator_init(&orch, &policy, NULL);
        eni_fw_orchestrator_register_tool(&orch, &entry);
        st = eni_fw_orchestrator_dispatch(&orch, &ev, &call, &result);
    }
    printf("%s %s\n", eni_status_str(st), eni_status_str(result.status));
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("confirm"), "eni", HARNESS)


@pytest.mark.parametrize("variant", ["min", "fw"])
@pytest.mark.parametrize("verdict, expected", [
    ("allow", "ran OK OK"),
    ("deny", "ERR_POLICY_DENIED ERR_POLICY_DENIED"),
    ("confirm", "ERR_POLICY_DENIED ERR_POLICY_DENIED"),
])
def test_only_an_allowed_tool_runs(harness, variant, verdict, expected):
    assert run(harness, variant, verdict).stdout.strip() == expected
