# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""A peripheral's ``(irq N)`` must reach the device tree as a GIC SPI number.

The sample board describes QEMU's ``virt`` machine: a PL011 at 0x09000000
with irq 33 and a PL031 at 0x09010000 with irq 34. Those are GIC interrupt
IDs -- QEMU wires the UART to SPI 1 and the RTC to SPI 2, and SPIs start at
ID 32. A device tree ``interrupts = <0 N 4>`` cell holds the SPI number, not
the ID, so writing the ID there put the UART on SPI 33 (interrupt ID 65),
where nothing ever arrives.
"""

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "samples" / "eos_reference_board.kicad_pcb"


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "cad_pipeline", REPO / "tools" / "cad_pipeline.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _interrupts(dts):
    """Map each peripheral label to the cells of its ``interrupts``."""
    nodes = re.findall(r"(\w+): \S+ \{(.*?)\};", dts, re.S)
    out = {}
    for label, body in nodes:
        m = re.search(r"interrupts = <([^>]*)>;", body)
        if m:
            out[label] = m.group(1).split()
    return out


def test_sample_board_irqs_become_spi_numbers():
    tool = _load_tool()
    dts = tool.gen_device_tree(tool.parse_kicad_pcb(str(SAMPLE)))

    assert _interrupts(dts) == {
        "uart0": ["0", "1", "4"],
        "rtc0": ["0", "2", "4"],
    }


def test_a_peripheral_without_irq_has_no_interrupts():
    tool = _load_tool()
    board = tool.parse_kicad_pcb(str(SAMPLE))
    board.peripherals[0].irq = -1

    assert "uart0" not in _interrupts(tool.gen_device_tree(board))


@pytest.mark.parametrize("irq", [0, 15, 31])
def test_an_irq_below_the_spi_range_is_refused(irq):
    tool = _load_tool()
    board = tool.parse_kicad_pcb(str(SAMPLE))
    board.peripherals[0].irq = irq

    with pytest.raises(ValueError, match="uart0"):
        tool.gen_device_tree(board)
