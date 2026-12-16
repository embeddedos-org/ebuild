# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Copy mode must write its text files as UTF-8 whatever the host's codepage.

The generated READMEs contain characters such as U+2705 and box-drawing
lines, and were written with ``Path.write_text(text)``, which uses the locale
encoding. On Windows that is cp1252, which has no U+2705, so every
``ebuild generate-project`` run stopped with UnicodeEncodeError part way
through the output directory.
"""

from pathlib import Path

from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator


def _generate(tmp_path: Path) -> Path:
    for name in ("eos", "eboot"):
        (tmp_path / name).mkdir()
    out = tmp_path / "out"
    EosProjectGenerator(
        eos_repo=str(tmp_path / "eos"), eboot_repo=str(tmp_path / "eboot")
    ).generate(EosHardwareAnalyzer().interpret_text("nRF52840 with BLE and I2C"), str(out))
    return out


def test_every_generated_text_file_is_utf8(tmp_path: Path) -> None:
    out = _generate(tmp_path)
    for rel in (
        "README.md",
        "eos/README.md",
        "eos/CMakeLists.txt",
        "eos/include/eos/eos_config.h",
        "eboot/README.md",
        "eboot/CMakeLists.txt",
    ):
        (out / rel).read_bytes().decode("utf-8")


def test_non_ascii_text_survives(tmp_path: Path) -> None:
    out = _generate(tmp_path)
    assert "\u2705 Enabled" in (out / "eos" / "README.md").read_text(encoding="utf-8")
    assert "\u2192" in (out / "eboot" / "README.md").read_text(encoding="utf-8")
    assert "\u251c\u2500\u2500" in (out / "README.md").read_text(encoding="utf-8")
