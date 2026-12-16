# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``generate-project --file`` reads a design file the way ``analyze --file`` does."""

import pytest
from click.testing import CliRunner

from ebuild.cli.commands import cli
from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator

EAGLE = """<?xml version="1.0" encoding="utf-8"?>
<eagle version="9.6"><drawing><schematic><parts>
<part name="U1" library="st" deviceset="STM32F407VGT6" device=""/>
<part name="U2" library="bosch" deviceset="BME280" device=""/>
</parts></schematic></drawing></eagle>
"""

NOTES = "MCU: nRF52840\nSensors: BME280, with a W25Q128 for logs\nRadio: BLE\n"

BOM = "Reference,Value\nU1,STM32F407VGT6\nU2,BME280\n"


class Stop(Exception):
    """Ends the command once the profile is known; nothing is cloned."""


@pytest.mark.parametrize("name, content", [
    ("board.sch", EAGLE), ("notes.txt", NOTES), ("bom.csv", BOM),
])
def test_profile_matches_interpret_file(tmp_path, monkeypatch, name, content):
    design = tmp_path / name
    design.write_text(content, encoding="utf-8")
    seen = []

    def capture(self, profile):
        seen.append(profile)
        raise Stop

    monkeypatch.setattr(EosProjectGenerator, "resolve_manifest", capture)

    CliRunner().invoke(cli, [
        "generate-project", "--file", str(design),
        "--eos-repo", str(tmp_path), "--eboot-repo", str(tmp_path),
    ])

    expected = EosHardwareAnalyzer().interpret_file(str(design))
    assert len(seen) == 1
    assert seen[0].mcu == expected.mcu
    assert seen[0].peripherals == expected.peripherals
    assert "BME280" in [p.name for p in seen[0].peripherals]
