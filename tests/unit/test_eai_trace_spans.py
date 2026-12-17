# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tracing goes on after the span table has filled up once.

Finished spans were never released, so every span after the 256th was refused.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include "eai_fw/observability.h"

static eai_fw_observability_t obs;

int main(void) {
    char name[32];
    int failed = 0;
    eai_fw_obs_init(&obs, true);
    eai_fw_obs_span_start(&obs, "outer", NULL);
    for (int i = 0; i < 1000; i++) {
        snprintf(name, sizeof(name), "span-%d", i);
        failed += eai_fw_obs_span_start(&obs, name, "outer") != EAI_OK;
        failed += eai_fw_obs_span_end(&obs, name) != EAI_OK;
    }
    printf("failed=%d count=%d first=%s second=%s last=%s\n", failed,
           obs.span_count, obs.spans[0].name, obs.spans[1].name,
           obs.spans[obs.span_count - 1].name);
    printf("outer=%d\n", eai_fw_obs_span_end(&obs, "outer"));

    /* only active spans: there is nothing to drop */
    eai_fw_obs_init(&obs, true);
    for (int i = 0; i < EAI_OBS_MAX_SPANS; i++)
        eai_fw_obs_span_start(&obs, "busy", NULL);
    printf("full=%d count=%d\n",
           eai_fw_obs_span_start(&obs, "more", NULL) == EAI_ERR_NOMEM,
           obs.span_count);
    return 0;
}
"""


def test_the_oldest_finished_spans_make_room(tmp_path):
    assert run(build(tmp_path, "eai", HARNESS)).stdout.splitlines() == [
        "failed=0 count=256 first=outer second=span-745 last=span-999",
        "outer=0",
        "full=1 count=256",
    ]
