# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Compile and run one EoSuite C app with its terminal and shell replaced.

The terminal apps in ``layers/eosuite/src`` read stdin, draw to a console and
hand work to ``system()``. ``PRELUDE`` goes in front of an ``#include`` of the
app's source file: keys come from ``next_keys``, nothing sleeps, and every
shell command is printed as ``CMD<...>`` instead of being executed.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EOSUITE = Path(__file__).resolve().parents[1] / "layers" / "eosuite"

PRELUDE = r"""
#include "platform.h"
#undef CLEAR_SCREEN
#define CLEAR_SCREEN() ((void)0)
#undef SLEEP_MS
#define SLEEP_MS(ms) ((void)0)

static int fake_system_result = 0;
static int fake_system(const char *cmd) {
    printf("CMD<%s>\n", cmd);
    return fake_system_result;
}
#define system(cmd) fake_system(cmd)

static const int *next_keys = NULL;   /* zero-terminated */
void platform_init(void) {}
void platform_cleanup(void) {}
void term_set_cursor(int row, int col) { (void)row; (void)col; }
void term_hide_cursor(void) {}
void term_show_cursor(void) {}
void term_get_size(int *rows, int *cols) { *rows = 24; *cols = 80; }
void term_set_color(int fg, int bg) { (void)fg; (void)bg; }
void term_reset_color(void) {}
void key_flush(void) {}
int  key_available(void) { return 1; }
int  key_read(void) {
    return (next_keys && *next_keys) ? *next_keys++ : KEY_ESCAPE;
}
"""


def c_compiler():
    return shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")


needs_c_compiler = pytest.mark.skipif(
    c_compiler() is None, reason="no C compiler on PATH")


def build(directory, source, *extra):
    """Compile ``source`` (plus ``extra`` gcc arguments); return the binary."""
    harness = Path(directory) / "harness.c"
    harness.write_text(source, encoding="utf-8")
    binary = Path(directory) / ("harness.exe" if os.name == "nt" else "harness")
    command = [c_compiler(), str(harness), "-o", str(binary), "-w", "-O1",
               "-I", str(EOSUITE / "include"), "-I", str(EOSUITE / "src"),
               *[str(arg) for arg in extra]]
    command += ["-lws2_32"] if sys.platform == "win32" else ["-lm", "-lpthread"]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return binary


def run(binary, stdin="", args=(), **kwargs):
    """Run ``binary`` with ``stdin`` typed at it."""
    kwargs.setdefault("timeout", 60)
    return subprocess.run([str(binary), *args], input=stdin, encoding="utf-8",
                          errors="replace", capture_output=True, **kwargs)
