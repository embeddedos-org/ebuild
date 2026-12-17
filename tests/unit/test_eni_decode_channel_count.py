# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A packet with no channels, or more than it can hold, is not decoded.

More than 256 channels read past the packet; none at all divided by zero and
came back as "idle" with 95 % confidence.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "neuralink.h"

static int reported;
static void on_intent(const char *intent, float confidence, void *ctx) { reported++; }

int main(int argc, char **argv) {
    static eni_nl_packet_t pkt;
    char intent[32] = "-";
    float confidence = 0;
    eni_nl_config_t cfg = { .on_intent = on_intent };
    eni_neuralink_init(&cfg);
    pkt.channel_count = strtoul(argv[1], NULL, 10);
    int rc = eni_neuralink_decode_intent(&pkt, intent, sizeof(intent), &confidence);
    printf("%d %s reported=%d\n", rc, intent, reported);
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("decode"), "eni", HARNESS)


@pytest.mark.parametrize("channels, expected", [
    (0, "-1 - reported=0"),
    (257, "-1 - reported=0"),
    (1024, "-1 - reported=0"),
    (1, "0 idle reported=1"),
    (256, "0 idle reported=1"),
])
def test_the_channel_count_is_checked(harness, channels, expected):
    assert run(harness, channels).stdout.strip() == expected
