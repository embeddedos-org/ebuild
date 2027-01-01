# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A KiCad schematic saved with a UTF-8 byte order mark must still parse.

Some editors and tools (Windows PowerShell 5's ``Set-Content -Encoding
UTF8``, Notepad's "UTF-8 with BOM") write U+FEFF before ``(kicad_sch``.
KiCadParser read the file as plain UTF-8, so the BOM stayed in the text, the
S-expression reader returned it as an atom, and the whole schematic was
reported as "Empty or invalid schematic" with no components.
"""

from pathlib import Path

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.kicad_parser import KiCadParser

_SCHEMATIC = '''(kicad_sch (version 20231120) (generator "eeschema")
  (title_block (title "Sensor board"))
  (symbol (lib_id "MCU_ST_STM32F4:STM32F407VGTx") (at 100 50 0)
    (property "Reference" "U1")
    (property "Value" "STM32F407VGTx")
  )
  (symbol (lib_id "Sensor_Temperature:TMP102") (at 150 50 0)
    (property "Reference" "U2")
    (property "Value" "TMP102")
  )
)
'''


def _write(tmp_path: Path, encoding: str) -> Path:
    sch = tmp_path / "board.kicad_sch"
    sch.write_text(_SCHEMATIC, encoding=encoding)
    return sch


def test_schematic_with_bom_parses_like_one_without(tmp_path: Path) -> None:
    result = KiCadParser().parse(str(_write(tmp_path, "utf-8-sig")))

    assert result.errors == []
    assert result.version == "20231120"
    assert result.title == "Sensor board"
    assert [c.reference for c in result.components] == ["U1", "U2"]


def test_schematic_without_bom_is_unchanged(tmp_path: Path) -> None:
    result = KiCadParser().parse(str(_write(tmp_path, "utf-8")))

    assert result.errors == []
    assert [c.reference for c in result.components] == ["U1", "U2"]


def test_analyzer_reads_components_of_a_bom_prefixed_schematic(tmp_path: Path) -> None:
    profile = EosHardwareAnalyzer().interpret_kicad(str(_write(tmp_path, "utf-8-sig")))

    # The structured path, not the text fallback: the component database
    # finds TMP102 by its value, and confidence is the parser's 0.85.
    assert profile.mcu == "STM32F4"
    assert any(p.name == "TMP102" for p in profile.peripherals)
    assert profile.confidence == 0.85
