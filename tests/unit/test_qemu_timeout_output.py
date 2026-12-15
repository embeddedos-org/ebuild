# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Serial output captured before a QEMU timeout must not be thrown away.

A guest that never powers off is ended by the timeout, and the serial output
it printed up to then is the only evidence of how far it got. On POSIX,
CPython's subprocess.run() puts that output on TimeoutExpired as *bytes* even
with text=True (only the Windows branch re-collects it as str). _boot_qemu()
kept it only when it was a str, and never kept stderr at all, so on Linux a
guest that printed both success markers and then hung was reported as
"EoS BOOT: marker not found" with an empty boot log.
"""

import subprocess
import sys

import pytest
from click.testing import CliRunner

from ebuild.cli import integration
from ebuild.cli.commands import cli


def _run_qemu_that_times_out(tmp_path, monkeypatch, *, stdout, stderr):
    build_dir = tmp_path / "_integration_build"
    build_dir.mkdir()
    (build_dir / "initramfs.cpio.gz").write_bytes(b"")
    kernel = tmp_path / "vmlinuz"
    kernel.write_bytes(b"")

    def timing_out_qemu(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs["timeout"],
                                        output=stdout, stderr=stderr)

    monkeypatch.setattr(integration.subprocess, "run", timing_out_qemu)
    result = CliRunner().invoke(cli, [
        "qemu", "--skip-build", "--build-dir", str(build_dir),
        "--kernel", str(kernel), "--timeout", "1",
    ])
    boot_log = (build_dir / "boot-x86_64.log").read_text(encoding="utf-8")
    return result, boot_log


@pytest.mark.parametrize("as_bytes", [True, False], ids=["posix-bytes", "windows-str"])
def test_output_before_a_timeout_reaches_the_verdict_and_boot_log(
    tmp_path, monkeypatch, as_bytes
):
    stdout = "Linux version 6.1\nEoS booted successfully\nTEST_PASSED=true\n"
    stderr = "qemu-system-x86_64: warning: host doesn't support feature\n"
    if as_bytes:
        stdout, stderr = stdout.encode(), stderr.encode()

    result, boot_log = _run_qemu_that_times_out(
        tmp_path, monkeypatch, stdout=stdout, stderr=stderr)

    assert "EoS booted successfully" in boot_log
    assert "warning: host doesn't support feature" in boot_log
    assert result.exit_code == 0, result.output
    assert "QEMU sanity test PASSED" in result.output


def test_undecodable_serial_bytes_do_not_lose_the_rest(tmp_path, monkeypatch):
    result, boot_log = _run_qemu_that_times_out(
        tmp_path, monkeypatch,
        stdout=b"\xff\xfe garbage\nEoS booted successfully\nTEST_PASSED=true\n",
        stderr=None)

    assert "EoS booted successfully" in boot_log
    assert result.exit_code == 0, result.output


def test_undecodable_serial_bytes_do_not_crash_the_normal_path(tmp_path, monkeypatch):
    """A guest that prints an undecodable byte and then powers off normally.

    This does not go through the timeout path at all. ``text=True`` without an
    explicit ``errors`` decodes strictly, so one byte the host cannot decode
    raised UnicodeDecodeError straight out of ``_boot_qemu`` -- only
    TimeoutExpired and FileNotFoundError are caught there.

    The fake QEMU is a real child process, and the kwargs ``_boot_qemu`` chose
    are handed to the real ``subprocess.run`` unchanged, so the decoding under
    test is CPython's own rather than something this test performs.
    """
    real_run = subprocess.run
    build_dir = tmp_path / "_integration_build"
    build_dir.mkdir()
    (build_dir / "initramfs.cpio.gz").write_bytes(b"")
    kernel = tmp_path / "vmlinuz"
    kernel.write_bytes(b"")

    def qemu_printing_an_undecodable_byte(cmd, **kwargs):
        tail = b"\nEoS booted successfully\nTEST_PASSED=true\n"
        source = (
            "import sys; sys.stdout.buffer.write("
            f"bytes([0xff, 0xfe]) + {tail!r})"
        )
        return real_run([sys.executable, "-c", source], **kwargs)

    monkeypatch.setattr(integration.subprocess, "run", qemu_printing_an_undecodable_byte)
    result = CliRunner().invoke(cli, [
        "qemu", "--skip-build", "--build-dir", str(build_dir),
        "--kernel", str(kernel), "--timeout", "30",
    ])
    boot_log = (build_dir / "boot-x86_64.log").read_text(encoding="utf-8")

    assert "EoS booted successfully" in boot_log
    assert result.exit_code == 0, result.output


def test_a_timeout_with_no_output_is_still_a_failure(tmp_path, monkeypatch):
    result, boot_log = _run_qemu_that_times_out(
        tmp_path, monkeypatch, stdout=None, stderr=None)

    assert boot_log == ""
    assert result.exit_code == 1
    assert "QEMU sanity test FAILED" in result.output
