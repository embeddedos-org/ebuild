# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A workflow paused by one of its steps can be resumed.

The run loop stopped on a pause, but then set the state to IDLE and logged
"workflow completed", so the remaining steps never ran and resume() refused.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <string.h>
#include "eai_fw/eai_framework.h"

static eai_fw_orchestrator_t orch;
static eai_tool_registry_t tools;

static eai_status_t work(const eai_kv_t *a, int n, eai_tool_result_t *r) {
    printf("work ");
    return EAI_OK;
}
static eai_status_t hold(const eai_kv_t *a, int n, eai_tool_result_t *r) {
    printf("pause ");
    return eai_fw_orch_pause(&orch);
}
static void add(const char *name, eai_tool_exec_fn fn) {
    eai_tool_t t = {0};
    strcpy(t.name, name);
    t.exec = fn;
    eai_tool_register(&tools, &t);
}

int main(void) {
    const char *order[] = {"work", "pause", "work", "pause"};
    static eai_workflow_t wf;
    eai_status_t st;
    eai_tool_registry_init(&tools);
    add("work", work);
    add("pause", hold);
    wf.name = "wf";
    wf.step_count = 4;
    for (int i = 0; i < 4; i++)
        wf.steps[i] = (eai_workflow_step_t){ .type = EAI_STEP_TOOL_CALL,
            .name = order[i], .target = order[i],
            .next_on_success = -1, .next_on_failure = -1 };

    eai_fw_orch_init(&orch, NULL, &tools, NULL, NULL);
    eai_fw_orch_load_workflow(&orch, &wf);
    st = eai_fw_orch_run(&orch);
    printf("%d paused=%d step=%d\n", st, orch.state == EAI_ORCH_PAUSED,
           orch.current_step);
    st = eai_fw_orch_resume(&orch);
    printf("%d paused=%d step=%d\n", st, orch.state == EAI_ORCH_PAUSED,
           orch.current_step);
    st = eai_fw_orch_resume(&orch);
    printf("%d idle=%d\n", st, orch.state == EAI_ORCH_IDLE);
    return 0;
}
"""


def test_a_paused_workflow_continues_where_it_stopped(tmp_path):
    assert run(build(tmp_path, "eai", HARNESS)).stdout.splitlines() == [
        "work pause 0 paused=1 step=2",
        "work pause 0 paused=1 step=4",
        "0 idle=1",
    ]
