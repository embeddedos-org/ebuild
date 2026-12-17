# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The latency of an ENI tool call is right across a second boundary.

A call from 0.9 s to 1.1 s was reported as 1000 ms, because the negative
nanosecond difference was dropped.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include "eni/common.h"
#include "eni_platform/platform.h"

static uint64_t took;

static eni_status_t slow(const eni_tool_call_t *c, eni_tool_result_t *r) {
    uint64_t start = eni_platform_monotonic_ms();
    eni_platform_sleep_ms(500);
    took = eni_platform_monotonic_ms() - start;
    return ENI_OK;
}

int main(void) {
    static eni_tool_registry_t reg;
    static eni_tool_result_t result;
    eni_tool_entry_t entry = {"slow", "", slow};
    eni_tool_call_t call = { .tool = "slow" };
    eni_tool_registry_init(&reg);
    eni_tool_register(&reg, &entry);
    while (eni_timestamp_now().nsec < 700000000) eni_platform_sleep_ms(5);
    eni_tool_exec(&reg, &call, &result);
    printf("%u %u\n", (unsigned)took, result.latency_ms);
    return 0;
}
"""


def test_a_call_that_crosses_a_second(tmp_path):
    took, reported = map(int, run(build(tmp_path, "eni", HARNESS)).stdout.split())
    assert took >= 450
    assert abs(reported - took) < 200
