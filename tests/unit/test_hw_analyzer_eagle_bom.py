# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""An Eagle schematic saved with a UTF-8 BOM must still be read as Eagle.

interpret_file sniffs a .sch for "<?xml" / "<eagle" after str.strip(), which
does not remove a leading U+FEFF. A BOM-prefixed Eagle file was routed to the
KiCad path, which fell back to plain-text keyword matching and lost the
component lookup (the BME280 sensor and its bus disappeared).
"""

from ebuild.eos_ai.eagle_parser import EagleParser
from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer

_EAGLE = """<?xml version="1.0" encoding="utf-8"?>
<eagle version="9.6.2">
  <drawing>
    <schematic>
      <parts>
        <part name="U1" library="mcu" deviceset="STM32F407" device="" value="STM32F407VG"/>
        <part name="U2" library="sensor" deviceset="BME280" device="" value="BME280"/>
      </parts>
    </schematic>
  </drawing>
</eagle>
"""

_BOM = b"\xef\xbb\xbf"


def _write(path, bom):
    path.write_bytes((_BOM if bom else b"") + _EAGLE.encode("utf-8"))
    return path


def _summary(profile):
    return (
        profile.mcu,
        profile.arch,
        profile.confidence,
        [(p.name, p.peripheral_type, p.bus) for p in profile.peripherals],
    )


def test_bom_prefixed_eagle_file_is_interpreted_like_one_without(tmp_path):
    plain = _write(tmp_path / "plain.sch", bom=False)
    with_bom = _write(tmp_path / "bom.sch", bom=True)
    analyzer = EosHardwareAnalyzer()

    expected = _summary(analyzer.interpret_file(str(plain)))
    actual = _summary(analyzer.interpret_file(str(with_bom)))

    assert actual == expected
    assert actual[0] == "STM32F4"
    assert actual[3] == [("BME280", "i2c", "i2c")]


def test_eagle_parser_reads_bom_prefixed_file(tmp_path):
    result = EagleParser().parse(str(_write(tmp_path / "bom.sch", bom=True)))

    assert not result.errors
    assert [c.value for c in result.components] == ["STM32F407VG", "BME280"]


def test_bom_prefixed_eagle_extension_is_interpreted(tmp_path):
    profile = EosHardwareAnalyzer().interpret_file(
        str(_write(tmp_path / "board.eagle", bom=True))
    )

    assert "BME280" in [p.name for p in profile.peripherals]
