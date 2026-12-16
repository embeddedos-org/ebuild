# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Arrow keys in the serial terminal do not send control characters.

The key codes for the arrows are 256 to 259 and were cut to one byte, so Up,
Down, Left and Right sent 0, 1, 2 and 3. Right was Ctrl+C: it interrupted
whatever ran on the device.
"""

import sys

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = [
    needs_c_compiler,
    pytest.mark.skipif(sys.platform != "win32", reason="stubs the Win32 port"),
]

# The port is replaced; what the terminal writes to it is printed in hex.
HARNESS = PRELUDE + r"""
static HANDLE open_port(void) { return (HANDLE)1; }
static BOOL write_port(const unsigned char *data, DWORD size) {
    printf("SENT");
    for (DWORD i = 0; i < size; i++) printf(" %02x", data[i]);
    printf("\n");
    return TRUE;
}
#define CreateFileA(...) open_port()
#define GetCommState(h, dcb) TRUE
#define SetCommState(h, dcb) TRUE
#define SetCommTimeouts(h, t) TRUE
#define ReadFile(...) FALSE
#define WriteFile(h, data, size, written, o) write_port(data, size)
#define CloseHandle(h) TRUE
#include "serial_term.c"
int main(void) {
    static const int keys[] = { KEY, 29, 'x', 0 };   /* 29 is Ctrl+] */
    next_keys = keys;
    run_serial_terminal();
    return 0;
}
"""


def sent(tmp_path, key):
    binary = build(tmp_path, HARNESS.replace("KEY,", key + ","))
    out = run(binary, "2\nCOM1\n9600\nN\n0\n").stdout
    return [line[5:] for line in out.splitlines() if line.startswith("SENT")]


@pytest.mark.parametrize("key, data", [
    ("KEY_UP", "1b 5b 41"),
    ("KEY_DOWN", "1b 5b 42"),
    ("KEY_RIGHT", "1b 5b 43"),
    ("KEY_LEFT", "1b 5b 44"),
    ("'a'", "61"),
    ("3", "03"),
    ("KEY_ENTER", "0a"),
    ("255", "ff"),
])
def test_bytes_sent(tmp_path, key, data):
    assert sent(tmp_path, key) == [data]
