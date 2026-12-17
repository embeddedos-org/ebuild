# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Events from the Neuralink provider contain the samples that were read.

The provider read a packet and returned an event without data, source or id.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "neuralink.h"

static eni_nl_packet_t seen;
static void on_packet(const eni_nl_packet_t *pkt, void *ctx) { seen = *pkt; }

int main(int argc, char **argv) {
    static eni_provider_t prov;
    static eni_event_t first, ev;
    eni_nl_config_t cfg = { .channels = atoi(argv[1]), .on_packet = on_packet };
    eni_neuralink_init(&cfg);
    eni_neuralink_connect(NULL);
    eni_provider_init(&prov, eni_neuralink_get_provider(), "nl", NULL);
    eni_provider_start(&prov);
    eni_provider_poll(&prov, &first);
    if (eni_provider_poll(&prov, &ev) != ENI_OK) return 1;
    printf("raw=%d source=%s version=%u new_id=%d floats=%d same=%d\n",
           ev.type == ENI_EVENT_RAW, ev.source, ev.version, ev.id == first.id + 1,
           (int)(ev.payload.raw.len / sizeof(float)),
           memcmp(ev.payload.raw.data, seen.channel_data, ev.payload.raw.len) == 0);
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("payload"), "eni", HARNESS)


@pytest.mark.parametrize("channels, delivered", [(32, 32), (256, 256), (1024, 256)])
def test_an_event_holds_one_sample_per_channel(harness, channels, delivered):
    assert run(harness, channels).stdout.strip() == (
        f"raw=1 source=neuralink version=1 new_id=1 floats={delivered} same=1")
