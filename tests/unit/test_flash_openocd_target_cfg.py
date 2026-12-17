# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``--target`` names an MCU; OpenOCD names its STM32 configs ``stm32f4x``.

OpenOCD ships ``target/stm32f4x.cfg``, not ``target/stm32f4.cfg``. Building
the path straight from the target meant the CLI default (``stm32f4``), and
the documented ``ebuild flash --tool openocd --target stm32f4``, asked
OpenOCD for a file that does not exist, so flashing and resetting failed
before touching the board.
"""

from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest

from ebuild.firmware.flash import flash, reset


@pytest.fixture
def record_run(monkeypatch):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


def _target_cfg(cmd) -> str:
    return cmd[cmd.index("-f", cmd.index("-f") + 1) + 1]


@pytest.mark.parametrize(
    "target, cfg",
    [
        ("stm32f4", "target/stm32f4x.cfg"),
        ("STM32F4", "target/stm32f4x.cfg"),
        ("stm32f407vg", "target/stm32f4x.cfg"),
        ("stm32h743", "target/stm32h7x.cfg"),
        ("stm32f1", "target/stm32f1x.cfg"),
        ("stm32c0", "target/stm32c0x.cfg"),
        ("stm32c031c6", "target/stm32c0x.cfg"),
        # Already OpenOCD's own name.
        ("stm32f4x", "target/stm32f4x.cfg"),
        # OpenOCD's L0/L1 configs have no "x".
        ("stm32l0", "target/stm32l0.cfg"),
        ("stm32l1", "target/stm32l1.cfg"),
        ("stm32l072", "target/stm32l0.cfg"),
        ("stm32l151cb", "target/stm32l1.cfg"),
        # L4 keeps the "x".
        ("stm32l476rg", "target/stm32l4x.cfg"),
        # Anything else is passed through as before.
        ("nrf52", "target/nrf52.cfg"),
        ("rp2040", "target/rp2040.cfg"),
    ],
)
def test_openocd_flash_uses_the_config_openocd_ships(tmp_path, record_run, target, cfg):
    image_path = tmp_path / "app.bin"
    image_path.write_bytes(b"\x00")

    flash(image_path, tool="openocd", target=target)

    assert _target_cfg(record_run[0]) == cfg


def test_openocd_reset_uses_the_config_openocd_ships(record_run):
    reset(tool="openocd", target="stm32f4")

    assert _target_cfg(record_run[0]) == "target/stm32f4x.cfg"
