# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""OpenOCD's ``program`` adds its address argument to the image's own.

``program <file> <offset>`` hands *offset* to ``flash write_image``, which
adds it to every load address the image carries. A raw ``.bin`` has none,
so the offset is where it lands. An ELF, Intel HEX or S-record file already
names its addresses, so passing ``--address 0x08000000`` (the CLI default)
moved an STM32 ELF linked at 0x08000000 to 0x10000000, where there is no
flash, and the flash failed.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from ebuild.firmware.flash import flash


@pytest.fixture
def record_run(monkeypatch):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def _program_command(calls) -> str:
    cmd = calls[0]
    return cmd[cmd.index("-c") + 1]


@pytest.mark.parametrize(
    "name, content",
    [
        # Executables are linked without an extension on Linux and macOS.
        ("app", b"\x7fELF\x01\x01\x01\x00"),
        ("app.elf", b"\x7fELF\x02\x01\x01\x00"),
        ("app.hex", b":020000040800F2\n:00000001FF\n"),
        ("app.srec", b"S00F000068656C6C6F202020202000003C\n"),
    ],
)
def test_openocd_does_not_offset_an_image_that_carries_its_addresses(
    tmp_path: Path, record_run, name, content
):
    image_path = tmp_path / name
    image_path.write_bytes(content)

    flash(image_path, tool="openocd", target="stm32f4", address=0x08000000)

    expected = "program {" + str(image_path) + "} verify reset exit"
    assert _program_command(record_run) == expected


@pytest.mark.parametrize(
    "content",
    [
        # A Cortex-M vector table: initial SP, then the reset handler.
        b"\x00\x00\x02\x20\x99\x01\x00\x08",
        # "S" then 0xB2, which is "\u00b2" (superscript two) as a character:
        # str.isdigit() accepts it, but it is not an S-record type digit.
        b"S\xb2\x00\x20\x99\x01\x00\x08",
    ],
)
def test_openocd_still_places_a_raw_binary_at_the_address(
    tmp_path, record_run, content
):
    image_path = tmp_path / "app.bin"
    image_path.write_bytes(content)

    flash(image_path, tool="openocd", target="stm32f4", address=0x08000000)

    expected = "program {" + str(image_path) + "} 0x8000000 verify reset exit"
    assert _program_command(record_run) == expected
