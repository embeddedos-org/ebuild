# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A "*" policy rule also covers a workflow step that names no target.

An inference step may leave its target out. "*" did not match the missing
value, so a deny-all rule let the step run.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <string.h>
#include "eai_fw/eai_framework.h"

static eai_status_t load(eai_runtime_t *rt, const eai_model_manifest_t *m,
                         const char *path) { return EAI_OK; }
static eai_status_t infer(eai_runtime_t *rt, const eai_inference_input_t *in,
                          eai_inference_output_t *out) {
    printf("inferred ");
    return EAI_OK;
}
static const eai_runtime_ops_t ops = {
    .name = "fake", .load_model = load, .infer = infer };

/* argv: action (deny or audit), resource of the rule ("any" means "*") */
int main(int argc, char **argv) {
    static eai_fw_runtime_manager_t rts;
    static eai_workflow_t wf;
    static eai_model_manifest_t manifest;
    eai_fw_policy_t policy;
    eai_fw_orchestrator_t orch;
    eai_policy_rule_t rule = { .subject = "*",
        .resource = strcmp(argv[2], "any") == 0 ? "*" : argv[2],
        .operation = "*", .action = strcmp(argv[1], "deny") == 0
                                    ? EAI_POLICY_DENY : EAI_POLICY_AUDIT };

    eai_fw_policy_init(&policy);
    eai_fw_policy_add_rule(&policy, &rule);
    eai_fw_rtmgr_init(&rts);
    eai_fw_rtmgr_add(&rts, &ops);
    eai_fw_rtmgr_load_model(&rts, 0, &manifest, "model");

    wf.name = "wf";
    wf.step_count = 1;
    wf.steps[0] = (eai_workflow_step_t){ .type = EAI_STEP_INFER, .name = "think",
        .params = { {"text", "hi"} }, .param_count = 1,
        .next_on_success = -1, .next_on_failure = -1 };
    eai_fw_orch_init(&orch, &rts, NULL, NULL, &policy);
    eai_fw_orch_load_workflow(&orch, &wf);
    puts(eai_status_str(eai_fw_orch_run(&orch)));
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("policy"), "eai", HARNESS)


# "any" stands for "*", which the C runtime on Windows expands to file names.
@pytest.mark.parametrize("action, resource, expected", [
    ("deny", "any", "ERR_PERMISSION"),
    ("deny", "some-tool", "inferred OK"),
    ("audit", "any", "inferred OK"),
])
def test_rules_for_a_step_without_a_target(harness, action, resource, expected):
    result = run(harness, action, resource)
    assert result.stdout.strip() == expected
    assert ("AUDIT: orchestrator -> (none)" in result.stderr) == (action == "audit")
