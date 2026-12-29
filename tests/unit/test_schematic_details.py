# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Malformed schematics: no crash, and the source file stays on record."""

import pytest

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.kicad_parser import KiCadParser

@pytest.fixture
def write(tmp_path):
    def _write(name, text):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return str(path)
    return _write


def test_kicad_empty_node_does_not_crash(write):
    r = KiCadParser().parse(write("k.kicad_sch", "(kicad_sch () (version 1))"))
    assert r.errors == [] and r.version == "1"


@pytest.mark.parametrize("name,text", [
    ("bad.kicad_sch", "stm32f407"), ("bad.sch", "<eagle>stm32f407"),
])
def test_text_fallback_still_records_the_source_file(write, name, text):
    path = write(name, text)
    profile = EosHardwareAnalyzer().interpret_file(path)
    assert profile.mcu_family == "STM32F4"
    assert profile.source_files == [path]
