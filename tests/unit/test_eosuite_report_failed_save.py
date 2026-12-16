# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A save that did not reach the disk is reported, not called "Saved".

Output is buffered, so a full disk usually shows up as an fclose() failure.
eNotepad, the session manager, ePaint, eBuffer and eWeb ignored it, and
eNotepad also cleared its "modified" flag, so ":q" then dropped the text.
"""

import os

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

DISK_FULL = """
static int fclose_on_full_disk(FILE *f) { fclose(f); return EOF; }
#define fclose(f) fclose_on_full_disk(f)
"""
PAINT_KEYS = "static const int keys[] = {'s', 'q', 0};\nnext_keys = keys;"

# app source, entry point, typed input ({0} is the target file), success text
SAVES = {
    "notepad": ("notepad.c", "run_notepad", "text\n:w\n{0}\n:q!\n", "Saved:"),
    "sessions": ("session_manager.c", "run_session_manager",
                 "a\nbox\nssh\nhost\n22\nme\nq\n", "'box' saved."),
    "paint": ("epaint.c", "run_epaint", "{0}\n", "Saved:"),
    "buffer": ("ebuffer.c", "run_ebuffer",
               "1\n1\nname\ntext\nEND\n5\n1\n{0}\n\n0\n", "Saved to:"),
}


def save(tmp_path, app, full):
    source, entry, typed, success = SAVES[app]
    setup = PAINT_KEYS if app == "paint" else ""
    binary = build(tmp_path, PRELUDE + (DISK_FULL if full else "")
                   + '#include "%s"\nint main(void) {\n%s\n%s(); return 0; }\n'
                   % (source, setup, entry))
    (tmp_path / ".config" / "EOSUITE").mkdir(parents=True)
    env = dict(os.environ, HOME=str(tmp_path), APPDATA=str(tmp_path))
    out = run(binary, typed.format(tmp_path / "out.txt"), env=env).stdout
    return success in out, "Error" in out


@pytest.mark.parametrize("app", sorted(SAVES))
def test_a_failed_save_is_an_error(tmp_path, app):
    assert save(tmp_path, app, full=True) == (False, True)


@pytest.mark.parametrize("app", sorted(SAVES))
def test_a_good_save_is_reported_as_before(tmp_path, app):
    assert save(tmp_path, app, full=False) == (True, False)


def test_notepad_keeps_the_text_marked_unsaved(tmp_path):
    binary = build(tmp_path, PRELUDE + DISK_FULL + '#include "notepad.c"\n'
                   + "int main(void) { run_notepad(); return 0; }\n")
    out = run(binary, "text\n:w\n%s\n:q\n:q!\n" % (tmp_path / "out.txt")).stdout
    assert "Unsaved changes!" in out


@pytest.mark.parametrize("target", ["missing/page.txt", "page.txt"])
def test_web_reports_whether_the_page_was_saved(tmp_path, target):
    binary = build(tmp_path, PRELUDE + r"""
#undef system
static int write_page(const char *cmd) {
    char path[600];
    const char *dir = getenv("TEMP") ? getenv("TEMP") : "/tmp";
    (void)cmd;
#ifndef _WIN32
    dir = "/tmp";
#endif
    snprintf(path, sizeof(path), "%s/eweb_page.tmp", dir);
    if (strncmp(cmd, "curl", 4) == 0) {
        FILE *f = fopen(path, "w");
        fputs("<p>hello", f);
        fclose(f);
    } else remove(path);
    return 0;
}
#define system(cmd) write_page(cmd)
#include "eweb.c"
int main(void) { run_eweb(); return 0; }
""")
    env = dict(os.environ, TEMP=str(tmp_path))
    out = run(binary, "1\ns\n%s\nq\n" % (tmp_path / target), env=env).stdout
    if target.startswith("missing"):
        assert "Error saving!" in out
    else:
        assert "Saved!" in out and "hello" in (tmp_path / target).read_text()
