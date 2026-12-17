# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""st-flash writes whatever file it is given as a raw binary.

``st-flash write <file> <addr>`` copies the file's bytes to *addr*. Given an
Intel HEX file it wrote the ASCII text of the records (``:020000040800F2``)
into flash, and given an ELF it wrote the ELF header to the vector table;
either way st-flash reported success and the board no longer booted. A HEX
file must be passed with ``--format ihex`` and no address (the records carry
their own), and st-flash has no ELF loader at all.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from ebuild.firmware.flash import FlashError, flash


@pytest.fixture
def record_run(monkeypatch):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def _image(tmp_path: Path, name: str, content: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(content)
    return path


def test_intel_hex_is_written_as_ihex_without_an_address(tmp_path, record_run):
    image = _image(tmp_path, "app.hex", b":020000040800F2\n:00000001FF\n")

    flash(image, tool="stflash", address=0x08000000)

    assert record_run == [["st-flash", "--format", "ihex", "write", str(image)]]


def test_elf_is_refused_instead_of_written_raw(tmp_path, record_run):
    image = _image(tmp_path, "app.elf", b"\x7fELF\x01\x01\x01\x00")

    with pytest.raises(FlashError, match="ELF"):
        flash(image, tool="stflash", address=0x08000000)

    assert record_run == []


def test_raw_binary_is_still_written_at_the_address(tmp_path, record_run):
    image = _image(tmp_path, "app.bin", b"\x00\x50\x00\x20\xc1\x01\x00\x08")

    flash(image, tool="stflash", address=0x08000000, extra_args=["--reset"])

    assert record_run == [
        ["st-flash", "--reset", "write", str(image), "0x8000000"]
    ]
