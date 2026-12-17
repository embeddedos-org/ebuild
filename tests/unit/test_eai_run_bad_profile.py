# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`eai run` fails when its profile or config file cannot be loaded.

The result of loading was ignored: a misspelt profile started the default agent
and exited 0.
"""

import pytest

from tests.ai_layers_c import build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def eai(tmp_path_factory):
    return build(tmp_path_factory.mktemp("eai"), "eai")


@pytest.mark.parametrize("option, message", [
    ("--profile", "Error: unknown profile 'missing'"),
    ("--config", "Error loading config: ERR_IO"),
])
def test_a_profile_or_config_that_cannot_be_loaded(eai, tmp_path, option, message):
    result = run(eai, "run", option, "missing", cwd=tmp_path)
    assert result.returncode == 1
    assert message in result.stderr
    assert "Starting EAI agent" not in result.stdout


def test_a_known_profile_still_runs(eai):
    result = run(eai, "run", "--profile", "industrial-gateway")
    assert result.returncode == 0
    assert "Connectors:  3" in result.stdout
