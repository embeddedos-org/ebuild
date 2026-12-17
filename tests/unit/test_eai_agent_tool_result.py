# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The agent shows the model what its tool call returned.

The prompt after a tool call was the same as the one before it, so the model
repeated the call until the iteration limit and never answered.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <string.h>
#include "eai_min/eai_min.h"

static int calls;

static eai_status_t load(eai_runtime_t *rt, const eai_model_manifest_t *m,
                         const char *path) { return EAI_OK; }
/* Asks for the temperature until the prompt contains it. */
static eai_status_t infer(eai_runtime_t *rt, const eai_inference_input_t *in,
                          eai_inference_output_t *out) {
    strcpy(out->text, strstr(in->text, "Tool get_temp returned: 21.5")
                          ? "It is 21.5 degrees" : "CALL:get_temp()");
    out->text_len = strlen(out->text);
    return EAI_OK;
}
static const eai_runtime_ops_t ops = {
    .name = "fake", .load_model = load, .infer = infer };

static eai_status_t get_temp(const eai_kv_t *a, int n, eai_tool_result_t *r) {
    calls++;
    strcpy(r->data, "21.5");
    r->len = 4;
    return EAI_OK;
}

int main(void) {
    static eai_min_runtime_t rt;
    static eai_tool_registry_t tools;
    static eai_min_agent_t agent;
    static eai_model_manifest_t manifest;
    eai_tool_t tool = { .name = "get_temp", .exec = get_temp };
    eai_agent_task_t task = { .goal = "Report the temperature", .max_iterations = 5 };

    eai_runtime_init(&rt.base, &ops);
    rt.initialized = true;
    eai_min_runtime_load(&rt, "model", &manifest);
    eai_tool_registry_init(&tools);
    eai_tool_register(&tools, &tool);
    eai_min_agent_init(&agent, &rt, &tools, NULL);
    eai_min_agent_run(&agent, &task);
    printf("calls=%d iterations=%d %s\n", calls, agent.iteration,
           eai_min_agent_output(&agent));
    return 0;
}
"""


def test_the_answer_uses_the_tool_result(tmp_path):
    result = run(build(tmp_path, "eai", HARNESS))
    assert result.stdout.strip() == "calls=1 iterations=2 It is 21.5 degrees"
