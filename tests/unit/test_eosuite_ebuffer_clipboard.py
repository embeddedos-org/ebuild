# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The terminal eBuffer tells the truth about the system clipboard.

The result of the clipboard command was ignored. Without xclip or xsel
"Copied to system clipboard!" was printed although nothing was copied, and a
paste emptied the slot and reported "Pasted 0 bytes". On Windows a paste
stored a UTF-8 byte order mark in front of the text.

The clipboard command is replaced; the user's clipboard is not touched.
"""

import os

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

HARNESS = PRELUDE + r"""
#undef system
/* argv[1]: what the clipboard holds; absent when there is no clipboard tool. */
static const char *clipboard;
static int clipboard_command(const char *cmd) {
    char path[600];
    const char *dir = "/tmp";
#ifdef _WIN32
    dir = getenv("TEMP");
#endif
    snprintf(path, sizeof(path), "%s/ebuffer_paste.tmp", dir);
    if (strncmp(cmd, "del", 3) == 0 || strncmp(cmd, "rm", 2) == 0) {
        remove(path);
        return 0;
    }
    /* The shell creates the redirect target even when the tool is missing. */
    if (strstr(cmd, "ebuffer_paste")) {
        FILE *f = fopen(path, "w");
        if (clipboard) fputs(clipboard, f);
        fclose(f);
    }
    return clipboard ? 0 : 1;
}
#define system(cmd) clipboard_command(cmd)
#include "ebuffer.c"
int main(int argc, char **argv) {
#ifdef BOM
    clipboard = "\xEF\xBB\xBFhello";
#else
    clipboard = argc > 1 ? argv[1] : NULL;
#endif
    run_ebuffer();
    return 0;
}
"""
STORE = "1\n1\nname\nkept\nEND\n"


@pytest.fixture(scope="module")
def ebuffer(tmp_path_factory):
    return build(tmp_path_factory.mktemp("ebuffer"), HARNESS)


def use(binary, tmp_path, typed, *clipboard):
    """Type ``typed`` after storing "kept" in slot 1, then save the slot."""
    saved = tmp_path / "saved.txt"
    out = run(binary, "%s%s5\n1\n%s\n\n0\n" % (STORE, typed, saved), clipboard,
              env=dict(os.environ, TEMP=str(tmp_path))).stdout
    return out, saved.read_text()


def test_a_failed_copy_is_reported(ebuffer, tmp_path):
    out, _ = use(ebuffer, tmp_path, "3\n1\n")
    assert "Could not copy to the system clipboard!" in out
    assert "Copied to" not in out


def test_a_failed_paste_keeps_the_slot(ebuffer, tmp_path):
    out, text = use(ebuffer, tmp_path, "4\n1\n")
    assert "clipboard is empty or cannot be read!" in out
    assert text == "kept\n"


def test_copy_and_paste_still_work(ebuffer, tmp_path):
    assert "Copied to system clipboard!" in use(ebuffer, tmp_path, "3\n1\n", "x")[0]
    out, text = use(ebuffer, tmp_path, "4\n1\n", "hello")
    assert "Pasted 5 bytes to slot 1." in out
    assert text == "hello"


def test_a_byte_order_mark_is_not_pasted(tmp_path):
    binary = build(tmp_path, "#define BOM\n" + HARNESS)
    out, text = use(binary, tmp_path, "4\n1\n")
    assert "Pasted 5 bytes to slot 1." in out
    assert text == "hello"
