// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#include <stdio.h>
#include <string.h>
#include "eai/common.h"
#include "eai_fw/eai_framework.h"

static int tests_run = 0, tests_passed = 0, tests_failed = 0;
#define TEST(name) do { tests_run++; printf("  TEST %-40s ", #name); } while(0)
#define PASS() do { tests_passed++; printf("[PASS]\n"); } while(0)
#define FAIL(msg) do { tests_failed++; printf("[FAIL] %s\n", msg); } while(0)

static void test_policy_init(void)
{
    TEST(policy_init);
    eai_fw_policy_t pol;
    eai_status_t st = eai_fw_policy_init(&pol);
    if (st != EAI_OK) { FAIL("init failed"); return; }
    if (pol.rule_count != 0) { FAIL("expected 0 rules"); return; }
    PASS();
}

static void test_policy_check(void)
{
    TEST(policy_check);
    eai_fw_policy_t pol;
    eai_fw_policy_init(&pol);

    eai_policy_rule_t rule = {
        .subject   = "orchestrator",
        .resource  = "tool1",
        .operation = "exec",
        .action    = EAI_POLICY_ALLOW,
    };
    eai_fw_policy_add_rule(&pol, &rule);

    eai_policy_action_t act = eai_fw_policy_check(&pol, "orchestrator", "tool1", "exec");
    if (act != EAI_POLICY_ALLOW) { FAIL("should allow orchestrator/tool1/exec"); return; }

    act = eai_fw_policy_check(&pol, "orchestrator", "tool2", "exec");
    if (act != EAI_POLICY_ALLOW) { FAIL("default policy should allow unregistered resource"); return; }
    PASS();
}

static void test_connector_long_name(void)
{
    TEST(connector_long_name);
    static eai_fw_connector_mgr_t mgr;
    eai_fw_conn_mgr_init(&mgr);

    /* the longest name that fits must still be found */
    const char *fits = "modbus-plc-assembly-line-3-nort";   /* 31 chars */
    if (eai_fw_conn_add(&mgr, fits, &eai_connector_modbus_ops) != EAI_OK) {
        FAIL("31-char name refused");
        return;
    }
    if (!eai_fw_conn_find(&mgr, fits)) { FAIL("31-char name not found"); return; }

    /* a longer name used to be stored cut short, so find() never matched it */
    const char *too_long = "modbus-plc-assembly-line-3-north";  /* 32 chars */
    eai_status_t st = eai_fw_conn_add(&mgr, too_long, &eai_connector_modbus_ops);
    if (st == EAI_OK && !eai_fw_conn_find(&mgr, too_long)) {
        FAIL("added connector cannot be found by its name");
        return;
    }
    if (st != EAI_ERR_INVALID) { FAIL("expected EAI_ERR_INVALID"); return; }
    if (mgr.count != 1) { FAIL("refused connector was still added"); return; }
    PASS();
}

static void test_observability_counters(void)
{
    TEST(observability_counters);
    eai_fw_observability_t obs;
    eai_status_t st = eai_fw_obs_init(&obs, true);
    if (st != EAI_OK) { FAIL("obs init failed"); return; }

    eai_fw_obs_counter_inc(&obs, "events", 1.0);
    eai_fw_obs_counter_inc(&obs, "events", 1.0);
    eai_fw_obs_counter_inc(&obs, "events", 1.0);

    PASS();
}

static void test_observability_long_names(void)
{
    TEST(observability_long_names);
    static eai_fw_observability_t obs;
    eai_fw_obs_init(&obs, true);

    char name[EAI_OBS_METRIC_NAME + 8];
    memset(name, 'm', sizeof(name) - 1);
    name[sizeof(name) - 1] = '\0';

    /* a name that cannot be stored whole must be refused, not truncated */
    if (eai_fw_obs_counter_inc(&obs, name, 1.0) != EAI_ERR_INVALID) {
        FAIL("over-long metric name accepted"); return;
    }
    if (eai_fw_obs_gauge_set(&obs, name, 1.0) != EAI_ERR_INVALID) {
        FAIL("over-long gauge name accepted"); return;
    }
    if (obs.metric_count != 0) { FAIL("truncated metric created"); return; }
    if (eai_fw_obs_span_start(&obs, name, NULL) != EAI_ERR_INVALID) {
        FAIL("over-long span name accepted"); return;
    }
    if (obs.span_count != 0) { FAIL("truncated span created"); return; }

    /* the longest name that fits keeps working */
    name[EAI_OBS_METRIC_NAME - 1] = '\0';
    eai_fw_obs_counter_inc(&obs, name, 1.0);
    eai_fw_obs_counter_inc(&obs, name, 1.0);
    if (obs.metric_count != 1 || obs.metrics[0].value != 2.0) {
        FAIL("longest metric name did not accumulate"); return;
    }
    if (eai_fw_obs_span_start(&obs, name, NULL) != EAI_OK ||
        eai_fw_obs_span_end(&obs, name) != EAI_OK) {
        FAIL("longest span name could not be ended"); return;
    }
    PASS();
}

int main(void)
{
    printf("=== EAI Framework Tests ===\n\n");

    test_policy_init();
    test_connector_long_name();
    test_policy_check();
    test_observability_counters();
    test_observability_long_names();

    printf("\n=== Results: %d/%d passed, %d failed ===\n",
           tests_passed, tests_run, tests_failed);
    return tests_failed > 0 ? 1 : 0;
}
