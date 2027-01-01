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
static void test_neuralink_packet_timestamp(void)
{
    TEST(neuralink_packet_timestamp);
    eni_nl_config_t cfg;
    memset(&cfg, 0, sizeof(cfg));
    cfg.sample_rate = 30000;
    if (eni_neuralink_init(&cfg) != 0) { FAIL("init failed"); return; }
    if (eni_neuralink_connect(NULL) != 0) { FAIL("connect failed"); return; }

    /* packet 30000 is one second of samples after packet 0 */
    eni_nl_packet_t pkt;
    for (int i = 0; i <= 30000; i++) {
        if (eni_neuralink_read_packet(&pkt) != 0) { FAIL("read failed"); eni_neuralink_deinit(); return; }
    }
    eni_neuralink_deinit();
    if (pkt.timestamp_us != 1000000ULL) { FAIL("timestamp is not 1 s"); return; }
    PASS();
}
#endif

int main(void)
{
    printf("=== ENI Provider Tests ===\n\n");
    test_simulator_ops_exist();
    test_provider_init();
#ifdef ENI_HAS_NEURALINK
    test_neuralink_packet_timestamp();
#endif
    printf("\n=== Results: %d/%d passed, %d failed ===\n",
           tests_passed, tests_run, tests_failed);
    return tests_failed > 0 ? 1 : 0;
}
