# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The serial terminal reports settings the port does not accept.

The result of SetCommState() was ignored, so a baud rate the driver refuses
left the port at its old speed under the heading "Connected to COM1 at
12345 baud", and all that arrived was noise.
"""

import sys

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = [
    needs_c_compiler,
    pytest.mark.skipif(sys.platform != "win32", reason="stubs the Win32 port"),
]


@pytest.fixture(scope="module")
def terminal(tmp_path_factory):
    """The serial terminal on a fake port that only accepts 9600 baud."""
    return build(tmp_path_factory.mktemp("serial"), PRELUDE + r"""
static HANDLE open_port(void) { return (HANDLE)1; }
static BOOL close_port(void) { puts("CLOSED"); return TRUE; }
#define CreateFileA(...) open_port()
#define GetCommState(h, dcb) TRUE
#define SetCommState(h, dcb) ((dcb)->BaudRate == 9600)
#define SetCommTimeouts(h, t) TRUE
#define ReadFile(...) FALSE
#define WriteFile(...) TRUE
#define CloseHandle(h) close_port()
#include "serial_term.c"
int main(void) {
    static const int keys[] = { 29, 'x', 0 };   /* 29 is Ctrl+] */
    next_keys = keys;
    run_serial_terminal();
    return 0;
}
""")


def test_a_rejected_baud_rate_is_an_error(terminal):
    out = run(terminal, "2\nCOM1\n12345\nN\n0\n").stdout
    assert "Error: cannot set COM1 to 12345 baud" in out
    assert "Connected" not in out
    assert out.count("CLOSED") == 1


def test_an_accepted_baud_rate_connects(terminal):
    out = run(terminal, "2\nCOM1\n9600\nN\n0\n").stdout
    assert "Connected to COM1 at 9600 baud" in out
    assert "Error" not in out
    assert out.count("CLOSED") == 1
