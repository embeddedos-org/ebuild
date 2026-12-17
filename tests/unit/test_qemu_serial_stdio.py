# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild qemu` must not hand stdio to two QEMU character devices.

Every QEMU_ARCHS entry passed both ``-nographic`` and ``-serial stdio``.
``-nographic`` already puts the serial port on stdio, multiplexed with the
monitor ("mon:stdio"). An explicit ``-serial stdio`` takes the serial port
away from that mux, so QEMU still gives the default monitor stdio of its
own, and then refuses to start:

    -serial stdio: cannot use stdio by multiple character devices

The guest never booted on any architecture, so the sanity test could only
ever report "EoS BOOT: marker not found".
"""

import subprocess

import pytest

from ebuild.cli import integration
from ebuild.cli.logger import Logger


def _stdio_backends(cmd):
    """How many character devices QEMU would open on stdio for *cmd*.

    Mirrors qemu_create_default_devices(): with -nographic, a default serial
    port and a default monitor share one "mon:stdio" mux; if either has been
    given explicitly, the remaining default gets stdio of its own.
    """
    args = list(cmd)
    explicit = [args[i + 1] for i, a in enumerate(args[:-1])
                if a in ("-serial", "-monitor")]
    users = sum(1 for value in explicit if value in ("stdio", "mon:stdio"))
    if "-nographic" in args:
        default_serial = "-serial" not in args
        default_monitor = "-monitor" not in args
        if default_serial and default_monitor:
            users += 1
        else:
            users += int(default_serial) + int(default_monitor)
    return users


@pytest.mark.parametrize("arch", sorted(integration.QEMU_ARCHS))
def test_qemu_command_line_uses_stdio_once(arch, tmp_path, monkeypatch):
    seen = {}

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(integration.subprocess, "run", fake_run)
    integration._boot_qemu(arch, tmp_path / "vmlinuz",
                           tmp_path / "initramfs.cpio.gz", 1, Logger())

    assert _stdio_backends(seen["cmd"]) == 1, seen["cmd"]
