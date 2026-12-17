# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The built-in EAI tools return valid JSON whatever their arguments contain.

Arguments come from model output and were copied into the JSON unescaped: a
quote broke it or added fields, and a long argument cut it off.
"""

import json

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "eai/common.h"
#include "eai/tools_builtin.h"

/* argv: tool, argument name, argument as hex */
int main(int argc, char **argv) {
    static eai_tool_registry_t reg;
    static eai_tool_result_t result;
    size_t n = strlen(argv[3]) / 2;
    char *value = calloc(1, n + 1);
    for (size_t i = 0; i < n; i++) {
        unsigned byte;
        sscanf(argv[3] + 2 * i, "%2x", &byte);
        value[i] = (char)byte;
    }
    eai_kv_t args[] = { {argv[2], value}, {"payload", "p"} };
    eai_tool_registry_init(&reg);
    eai_tools_register_builtins(&reg);
    eai_tool_exec(eai_tool_find(&reg, argv[1]), args, 2, &result);
    fwrite(result.data, 1, result.len, stdout);
    return result.status;
}
"""

TOOLS = [("mqtt.publish", "topic"), ("device.read_sensor", "sensor_id"),
         ("http.get", "url")]


@pytest.fixture(scope="module")
def call(tmp_path_factory):
    binary = build(tmp_path_factory.mktemp("tools"), "eai", HARNESS)
    return lambda tool, name, value: run(
        binary, tool, name, value.encode("utf-8").hex())


@pytest.mark.parametrize("tool, name", TOOLS)
@pytest.mark.parametrize("value", [
    "plain/value", 'x","status":500,"a":"b', "C:\\dir\\",
    "two\nlines\t\x01", "caf\u00e9",
])
def test_an_argument_comes_back_unchanged(call, tool, name, value):
    data = json.loads(call(tool, name, value).stdout)
    assert data[name] == value
    assert data.get("status") != 500


@pytest.mark.parametrize("tool, name", TOOLS)
def test_an_argument_that_does_not_fit_is_an_error(call, tool, name):
    result = call(tool, name, "x" * 5000)
    assert result.returncode != 0
    assert result.stdout == "error: argument too long"
