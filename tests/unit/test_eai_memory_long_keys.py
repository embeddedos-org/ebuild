# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The EAI key-value stores refuse a key they could not find again.

A key longer than its field was stored truncated, so get() missed it and every
set() of the same key added another entry.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "eai_min/memory_lite.h"
#include "eai_fw/memory.h"

static eai_mem_lite_t lite;
static eai_fw_memory_t fw;

static char *name(int length) {
    char *s = calloc(1, length + 1);
    memset(s, 'k', length);
    return s;
}

/* argv: store, key length, namespace length; sets the same key twice */
int main(int argc, char **argv) {
    char *key = name(atoi(argv[2])), *ns = name(atoi(argv[3]));
    const char *found;
    eai_status_t st;
    int count;
    if (strcmp(argv[1], "lite") == 0) {
        eai_mem_lite_init(&lite, NULL);
        eai_mem_lite_set(&lite, key, "old", false);
        st = eai_mem_lite_set(&lite, key, "new", false);
        found = eai_mem_lite_get(&lite, key);
        count = lite.count;
    } else {
        eai_fw_mem_init(&fw, NULL);
        eai_fw_mem_set(&fw, ns, key, "old", 0);
        st = eai_fw_mem_set(&fw, ns, key, "new", 0);
        found = eai_fw_mem_get(&fw, ns, key);
        count = fw.count;
    }
    printf("%s count=%d %s\n", eai_status_str(st), count, found ? found : "-");
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("memory"), "eai", HARNESS)


@pytest.mark.parametrize("store, key, namespace", [
    ("lite", 64, 1), ("lite", 200, 1),
    ("framework", 128, 1), ("framework", 5, 32),
])
def test_a_name_that_does_not_fit_is_refused(harness, store, key, namespace):
    assert run(harness, store, key, namespace).stdout.strip() == \
        "ERR_INVALID count=0 -"


@pytest.mark.parametrize("store, key, namespace", [
    ("lite", 63, 1), ("framework", 127, 31),
])
def test_the_longest_name_that_fits_works(harness, store, key, namespace):
    assert run(harness, store, key, namespace).stdout.strip() == "OK count=1 new"
