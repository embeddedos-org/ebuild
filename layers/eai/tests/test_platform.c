// SPDX-License-Identifier: MIT
// Copyright (c) 2026 EoS Project
// ISO/IEC 25000 | ISO/IEC/IEEE 15288:2023

#include <stdio.h>
#include <string.h>
#include "eai/common.h"
#include "eai/platform.h"

static int tests_run = 0, tests_passed = 0, tests_failed = 0;
#define TEST(name) do { tests_run++; printf("  TEST %-40s ", #name); } while(0)
#define PASS() do { tests_passed++; printf("[PASS]\n"); } while(0)
#define FAIL(msg) do { tests_failed++; printf("[FAIL] %s\n", msg); } while(0)

static void test_platform_detect(void)
{
    TEST(platform_detect);
    eai_platform_t plat;
    if (eai_platform_detect(&plat) != EAI_OK) { FAIL("detect failed"); return; }
    if (!plat.initialized || !plat.ops || !plat.ops->name) {
        FAIL("detected platform not initialized");
        return;
    }
    eai_platform_shutdown(&plat);
    PASS();
}

#ifdef EAI_PLATFORM_EOS_ENABLED
/* EAI_PLATFORM_EOS=ON used to fail to compile: the adapter did not match eai_platform_ops_t */
static void test_platform_eos_adapter(void)
{
    TEST(platform_eos_adapter);
    eai_platform_t plat;
    if (eai_platform_init(&plat, &eai_platform_eos_ops) != EAI_OK) {
        FAIL("init failed");
        return;
    }
    if (strcmp(plat.ops->name, "eos") != 0) { FAIL("wrong name"); return; }

    char info[64] = {0};
    if (plat.ops->get_device_info(&plat, info, sizeof(info)) != EAI_OK || info[0] == '\0') {
        FAIL("no device info");
        return;
    }
    int value = 0;
    if (plat.ops->read_gpio(&plat, 1, &value) != EAI_ERR_UNSUPPORTED) {
        FAIL("read_gpio should be unsupported");
        return;
    }
    eai_platform_shutdown(&plat);
    if (plat.initialized) { FAIL("still initialized after shutdown"); return; }
    PASS();
}
#endif

int main(void)
{
    printf("=== EAI Platform Tests ===\n\n");

    test_platform_detect();
#ifdef EAI_PLATFORM_EOS_ENABLED
    test_platform_eos_adapter();
#endif

    printf("\n=== Results: %d/%d passed, %d failed ===\n",
           tests_passed, tests_run, tests_failed);
    return tests_failed > 0 ? 1 : 0;
}
