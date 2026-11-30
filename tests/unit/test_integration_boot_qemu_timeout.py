# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A guest that boots but never powers off must keep its boot log.

QEMU runs until --timeout when the guest does not exit. CPython stores the
output captured so far on TimeoutExpired as bytes even with text=True, and
_boot_qemu() kept it only if it was a str, so every such boot returned no
lines and the success marker was never found.
"""

import subprocess
from pathlib import Path

from ebuild.cli import integration
from ebuild.cli.logger import Logger


def test_output_captured_before_the_timeout_is_returned(monkeypatch):
    def fake_run(cmd, **kwargs):
        assert kwargs.get("text") is True
        raise subprocess.TimeoutExpired(
            cmd, kwargs["timeout"],
            output=b"EoS booted successfully\nTEST_PASSED=true\n",
            stderr=b"qemu: terminating on signal\n",
        )

    monkeypatch.setattr(integration.subprocess, "run", fake_run)
    lines = integration._boot_qemu(
        "x86_64", Path("bzImage"), Path("initramfs.cpio.gz"), 1, Logger(),
    )
    assert "EoS booted successfully" in lines
    assert "TEST_PASSED=true" in lines
    assert "qemu: terminating on signal" in lines


def test_timeout_with_no_output_returns_no_lines(monkeypatch):
    def fake_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])

    monkeypatch.setattr(integration.subprocess, "run", fake_run)
    assert integration._boot_qemu(
        "x86_64", Path("bzImage"), Path("initramfs.cpio.gz"), 1, Logger(),
    ) == []
