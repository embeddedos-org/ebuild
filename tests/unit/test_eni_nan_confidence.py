# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An intent whose confidence is NaN does not get past ENI's threshold.

Every comparison with NaN is false, so "reject when lower than the minimum"
accepted it and the clamp to [0, 1] left it alone.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "eni_min/filter.h"
#include "eni_min/normalizer.h"

int main(int argc, char **argv) {
    float value = argv[1][0] == 'n' ? NAN : argv[1][0] == 'i' ? INFINITY
                                          : (float)atof(argv[1]);
    eni_min_filter_t filter;
    eni_min_normalizer_t norm;
    static eni_event_t intent, features, out;

    eni_min_filter_init(&filter, 0.8f, 0);
    eni_min_normalizer_init(&norm, ENI_MODE_INTENT);
    eni_event_init(&intent, ENI_EVENT_INTENT, "t");
    eni_event_set_intent(&intent, "go", value);
    eni_event_init(&features, ENI_EVENT_FEATURES, "t");
    eni_event_add_feature(&features, "f", value);

    printf("filter=%d ", eni_min_filter_accept(&filter, &intent));
    eni_min_normalizer_process(&norm, &intent, &out);
    printf("confidence=%.1f ", out.payload.intent.confidence);
    eni_min_normalizer_process(&norm, &features, &out);
    printf("feature=%.1f\n", out.payload.features.features[0].value);
    return 0;
}
"""


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    return build(tmp_path_factory.mktemp("nan"), "eni", HARNESS)


@pytest.mark.parametrize("value, expected", [
    ("nan", "filter=0 confidence=0.0 feature=0.0"),
    ("0.9", "filter=1 confidence=0.9 feature=0.9"),
    ("0.5", "filter=0 confidence=0.5 feature=0.5"),
    ("-1", "filter=0 confidence=0.0 feature=0.0"),
    ("inf", "filter=1 confidence=1.0 feature=1.0"),
])
def test_threshold_and_clamp(harness, value, expected):
    assert run(harness, value).stdout.strip() == expected
