# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Calibrating the Neuralink adapter again gives the same baseline as once.

While a calibrated device collected a new baseline, the unfinished sum was
already subtracted from the samples that went into it.
"""

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <math.h>
#include "neuralink.h"

/* The packet that follows 200 others, after calibrating on the last 100. */
static void sample(int calibrate_first, eni_nl_packet_t *pkt) {
    eni_nl_config_t cfg = { .channels = 8, .sample_rate = 1000 };
    eni_neuralink_init(&cfg);
    eni_neuralink_connect(NULL);
    if (calibrate_first) eni_neuralink_calibrate(100);
    else for (int i = 0; i < 100; i++) eni_neuralink_read_packet(pkt);
    eni_neuralink_calibrate(100);
    eni_neuralink_read_packet(pkt);
    eni_neuralink_deinit();
}

int main(void) {
    static eni_nl_packet_t once, twice;
    float worst = 0;
    sample(0, &once);
    sample(1, &twice);
    for (int ch = 0; ch < 8; ch++)
        worst = fmaxf(worst, fabsf(once.channel_data[ch] - twice.channel_data[ch]));
    printf("%u %u %.3f\n", once.sample_index, twice.sample_index, worst);
    return 0;
}
"""


def test_a_second_calibration_is_as_good_as_the_first(tmp_path):
    result = run(build(tmp_path, "eni", HARNESS))
    assert result.stdout.strip() == "200 200 0.000"
