# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Colour is decided for the stream a message goes to, not for stdout alone."""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

# The decision is made when ebuild.cli.logger is imported, so each case needs
# its own interpreter whose streams claim to be, or not to be, a terminal.
SCRIPT = """
import sys
sys.path.insert(0, {root!r})
sys.stdout.isatty = lambda: {stdout_tty}
sys.stderr.isatty = lambda: {stderr_tty}
from ebuild.cli.logger import Logger, enable_color
if {force}:
    enable_color()
log = Logger()
log.info("to stdout")
log.warning("to stderr")
log.error("to stderr")
"""

ESCAPE = b"\x1b["


def run(stdout_tty, stderr_tty, force=False):
    script = SCRIPT.format(root=str(REPO_ROOT), stdout_tty=stdout_tty,
                           stderr_tty=stderr_tty, force=force)
    result = subprocess.run([sys.executable, "-c", script],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert result.returncode == 0, result.stderr
    assert b"to stdout" in result.stdout and result.stderr.count(b"to stderr") == 2
    return ESCAPE in result.stdout, ESCAPE in result.stderr


@pytest.mark.parametrize("stdout_tty", [True, False])
@pytest.mark.parametrize("stderr_tty", [True, False])
def test_each_stream_is_coloured_only_if_it_is_a_terminal(stdout_tty, stderr_tty):
    assert run(stdout_tty, stderr_tty) == (stdout_tty, stderr_tty)


def test_enable_color_still_forces_both():
    assert run(False, False, force=True) == (True, True)
