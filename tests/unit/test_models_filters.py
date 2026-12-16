# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Every filter of ``ebuild models`` narrows the table, and the best fit with it."""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli

ALL_MODELS = 12


def models(*args):
    result = CliRunner().invoke(cli, ["models", *args])
    assert result.exit_code == 0, (result.output, result.exception)
    names = [line.split()[0] for line in result.output.splitlines()
             if line.startswith("  ") and "MB" in line and "Best fit" not in line]
    best = [line.split("RAM: ")[1].split()[0] for line in result.output.splitlines()
            if "Best fit" in line]
    return names, best, result.output


def test_no_filter_lists_everything():
    names, best, _ = models()
    assert len(names) == ALL_MODELS
    assert best == []


@pytest.mark.parametrize("target, expected", [
    ("stm32h7", {"tinyllama-1.1b-q2k"}),
    ("esp32s3", {"tinyllama-1.1b-q2k"}),
    ("raspi3", {"smollm-360m-q5", "qwen2-0.5b-q4", "phi-1.5-q4"}),
    ("imx8m", {"phi-2-q4"}),
    ("sifive_u", {"qwen2-1.5b-q4"}),
    ("x86_64", {"mistral-7b-q3k", "llama-3.2-8b-q4", "qwen2.5-7b-q4"}),
    ("raspi4", {"qwen2-1.5b-q4", "phi-2-q4", "gemma-2b-q4", "phi-mini-q4"}),
])
def test_target_filter_is_applied(target, expected):
    names, _, _ = models("--target", target)
    assert set(names) == expected


def test_best_fit_respects_the_tier_filter():
    names, best, _ = models("--tier", "micro", "--ram", "4096")
    assert names == ["tinyllama-1.1b-q2k"]
    assert best == ["tinyllama-1.1b-q2k"]


def test_best_fit_by_ram_alone_is_unchanged():
    _, best, _ = models("--ram", "4096")
    assert best == ["mistral-7b-q3k"]


@pytest.mark.parametrize("args", [
    ("--target", "msp430"), ("--ram", "1"), ("--tier", "large", "--ram", "100"),
])
def test_no_match_says_so(args):
    names, best, output = models(*args)
    assert names == [] and best == []
    assert "No model matches these filters." in output
