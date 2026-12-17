# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Every ENI provider with events gets its turn.

Polling always started with the first provider, so one that always has an event
kept all later providers from ever being polled.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include "eni_fw/provider_manager.h"

static eni_status_t busy(eni_provider_t *p, eni_event_t *ev) { return ENI_OK; }
static eni_status_t quiet(eni_provider_t *p, eni_event_t *ev) { return ENI_ERR_TIMEOUT; }
static const eni_provider_ops_t busy_ops = { .name = "busy", .poll = busy };
static const eni_provider_ops_t quiet_ops = { .name = "quiet", .poll = quiet };

static void ask(eni_fw_provider_manager_t *mgr, int times) {
    static eni_event_t ev;
    for (int i = 0; i < times; i++) {
        int index = -1;
        eni_fw_provider_manager_poll_any(mgr, &ev, &index);
        printf("%d ", index);
    }
    printf("\n");
}

int main(void) {
    static eni_fw_provider_manager_t mgr;
    eni_fw_provider_manager_init(&mgr);
    ask(&mgr, 1);
    eni_fw_provider_manager_add(&mgr, &busy_ops, "a", NULL);
    eni_fw_provider_manager_add(&mgr, &quiet_ops, "b", NULL);
    eni_fw_provider_manager_add(&mgr, &busy_ops, "c", NULL);
    eni_fw_provider_manager_start_all(&mgr);
    ask(&mgr, 5);
    eni_provider_stop(&mgr.providers[0]);
    ask(&mgr, 2);
    return 0;
}
"""


def test_busy_providers_take_turns(tmp_path):
    output = run(build(tmp_path, "eni", HARNESS)).stdout.splitlines()
    assert [line.split() for line in output] == [
        ["-1"],
        ["0", "2", "0", "2", "0"],
        ["2", "2"],
    ]
