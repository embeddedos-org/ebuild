# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild monitor` must not corrupt UTF-8 text split across serial reads.

The port is read in chunks of whatever bytes have arrived. A multi-byte
character (``°``, ``µ``, an emoji) can straddle two reads; decoding each
chunk on its own turned both halves into U+FFFD.
"""

import sys
import types

from click.testing import CliRunner

from ebuild.cli.commands import cli


def _fake_serial(chunks, end=KeyboardInterrupt):
    """A stand-in pyserial whose port yields *chunks*, then raises *end*."""

    class FakePort:
        def __init__(self, *args, **kwargs):
            self._chunks = list(chunks)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, size):
            if self._chunks:
                return self._chunks.pop(0)
            raise end

    module = types.ModuleType("serial")
    module.Serial = FakePort
    return module


def _monitor_output(monkeypatch, chunks, end=KeyboardInterrupt, exit_code=0):
    monkeypatch.setitem(sys.modules, "serial", _fake_serial(chunks, end))
    result = CliRunner().invoke(cli, ["monitor", "--port", "/dev/ttyUSB0"])
    assert result.exit_code == exit_code, result.output
    return result.output


def test_character_split_across_reads_is_kept(monkeypatch):
    data = "temp 23.5\u00b0C \U0001F525\n".encode("utf-8")
    degree = data.index(b"\xc2")
    flame = data.index(b"\xf0")
    chunks = [data[:degree + 1], data[degree + 1:flame + 2], data[flame + 2:]]

    output = _monitor_output(monkeypatch, chunks)

    assert "temp 23.5\u00b0C \U0001F525" in output
    assert "\ufffd" not in output


def test_invalid_bytes_are_still_replaced(monkeypatch):
    output = _monitor_output(monkeypatch, [b"ok \xff end\n"])

    assert "ok \ufffd end" in output


def test_empty_read_does_not_cut_a_split_character(monkeypatch):
    output = _monitor_output(monkeypatch, [b"cost 5\xe2\x82", b"", b"\xac\n"])

    assert "cost 5\u20ac" in output
    assert "\ufffd" not in output


def test_incomplete_tail_is_replaced_on_ctrl_c(monkeypatch):
    output = _monitor_output(monkeypatch, [b"last \xe2\x82"])

    assert "last \ufffd" in output


def test_incomplete_tail_is_replaced_on_serial_error(monkeypatch):
    output = _monitor_output(
        monkeypatch, [b"last \xe2\x82"], end=OSError("unplugged"), exit_code=1
    )

    assert "last \ufffd" in output
