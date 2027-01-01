// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#include <stdio.h>
#include <string.h>
#include "eni/common.h"
#ifdef ENI_HAS_NEURALINK
#include "neuralink.h"
#endif

static int tests_run = 0, tests_passed = 0, tests_failed = 0;
#define TEST(name) do { tests_run++; printf("  TEST %-40s ", #name); } while(0)
#define PASS() do { tests_passed++; printf("[PASS]\n"); } while(0)
#define FAIL(msg) do { tests_failed++; printf("[FAIL] %s\n", msg); } while(0)

extern const eni_provider_ops_t eni_provider_simulator_ops;

static void test_simulator_ops_exist(void)
{
    TEST(simulator_ops_exist);
    if (!eni_provider_simulator_ops.name) { FAIL("name is NULL"); return; }
    if (!eni_provider_simulator_ops.init) { FAIL("init is NULL"); return; }
    if (!eni_provider_simulator_ops.poll) { FAIL("poll is NULL"); return; }
    PASS();
}

static void test_provider_init(void)
{
    TEST(provider_init);
    eni_provider_t prov;
    eni_status_t st = eni_provider_init(&prov, &eni_provider_simulator_ops, "sim0", NULL);
    if (st != ENI_OK) { FAIL("init failed"); return; }
    if (strcmp(prov.name, "sim0") != 0) { FAIL("wrong name"); return; }
    PASS();
}

#ifdef ENI_HAS_NEURALINK
static void test_neuralink_provider_streams_on_its_own(void)
{
    TEST(neuralink_provider_streams_on_its_own);
    /* only the provider interface, as eni_fw_service_add_provider() uses it */
    eni_provider_t prov;
    if (eni_provider_init(&prov, eni_neuralink_get_provider(), "nl", NULL) != ENI_OK) { FAIL("init failed"); return; }
    if (eni_provider_start(&prov) != ENI_OK) { FAIL("start failed"); eni_provider_shutdown(&prov); return; }

    eni_event_t ev;
    eni_status_t st = eni_provider_poll(&prov, &ev);
    eni_provider_shutdown(&prov);
    if (st != ENI_OK) { FAIL("poll returned no event"); return; }
    PASS();
}

static void test_neuralink_provider_keeps_app_setup(void)
{
    TEST(neuralink_provider_keeps_app_setup);
    eni_nl_config_t cfg;
    memset(&cfg, 0, sizeof(cfg));
    cfg.channels = 8;
    eni_neuralink_init(&cfg);
    eni_neuralink_connect("dev-7");

    eni_provider_t prov;
    eni_provider_init(&prov, eni_neuralink_get_provider(), "nl", NULL);
    eni_provider_start(&prov);
    eni_nl_status_t status;
    eni_neuralink_get_status(&status);
    eni_provider_shutdown(&prov);
    if (status.electrode_count != 8) { FAIL("configuration was reset"); return; }
    if (strcmp(status.device_id, "dev-7") != 0) { FAIL("device was reconnected"); return; }
    PASS();
}
#endif

int main(void)
{
    printf("=== ENI Provider Tests ===\n\n");
    test_simulator_ops_exist();
    test_provider_init();
#ifdef ENI_HAS_NEURALINK
    test_neuralink_provider_streams_on_its_own();
    test_neuralink_provider_keeps_app_setup();
#endif
    printf("\n=== Results: %d/%d passed, %d failed ===\n",
           tests_passed, tests_run, tests_failed);
    return tests_failed > 0 ? 1 : 0;
}
