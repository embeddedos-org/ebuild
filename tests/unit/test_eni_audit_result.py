# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The ENI framework audits what really happened to an intent.

Every intent was audited as OK, also when the policy denied it or no tool
existed, and the routed, executed and denied metrics stayed at zero.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include "eni_fw/service.h"

static const char *intents[] = {"allowed", "denied", "missing", "broken"};
static int next;

static eni_status_t next_event(eni_provider_t *p, eni_event_t *ev) {
    if (next == 4) return ENI_ERR_TIMEOUT;
    eni_event_init(ev, ENI_EVENT_INTENT, "test");
    return eni_event_set_intent(ev, intents[next++], 0.9f);
}
static const eni_provider_ops_t ops = { .name = "fake", .poll = next_event };

static eni_status_t works(const eni_tool_call_t *c, eni_tool_result_t *r) {
    return ENI_OK;
}
static eni_status_t breaks(const eni_tool_call_t *c, eni_tool_result_t *r) {
    return ENI_ERR_IO;
}

int main(void) {
    static eni_fw_service_t svc;
    eni_config_t cfg;
    eni_tool_entry_t tools[] = { {"allowed", "", works}, {"denied", "", works},
                                 {"broken", "", breaks} };
    eni_config_load_defaults(&cfg, ENI_VARIANT_FRAMEWORK);
    cfg.policy.deny[0] = "denied";
    cfg.policy.deny_count = 1;
    eni_fw_service_init(&svc, &cfg);
    for (int i = 0; i < 3; i++)
        eni_fw_orchestrator_register_tool(&svc.orchestrator, &tools[i]);
    eni_fw_service_add_provider(&svc, &ops, "fake");
    eni_fw_service_start(&svc);
    for (int i = 0; i < 5; i++) eni_fw_service_tick(&svc);

    for (int i = 0; i < svc.observability.audit_count; i++)
        printf("%s %s\n", svc.observability.audit_log[i].action,
               eni_status_str(svc.observability.audit_log[i].result));
    eni_fw_metrics_t *m = &svc.observability.metrics;
    printf("routed=%d executed=%d denied=%d\n", (int)m->events_routed,
           (int)m->events_executed, (int)m->events_denied);
    return 0;
}
"""


def test_audit_and_metrics_follow_the_dispatch_result(tmp_path):
    assert run(build(tmp_path, "eni", HARNESS)).stdout.splitlines() == [
        "allowed OK",
        "denied ERR_POLICY_DENIED",
        "missing ERR_NOT_FOUND",
        "broken ERR_IO",
        "routed=4 executed=1 denied=1",
    ]
