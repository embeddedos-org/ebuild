# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A saved terminal session is read back the way it was entered.

sessions.cfg separates fields with "|" and has no escape for it. A session
named "lab|box" was saved, and the next start read "box" as its type, so it
could no longer be connected to.
"""

import os

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return build(tmp_path_factory.mktemp("sessions"), PRELUDE
                 + '#include "session_manager.c"\n'
                 + "int main(void) { run_session_manager(); return 0; }\n")


def session(manager, home, typed):
    (home / ".config" / "EOSUITE").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, APPDATA=str(home), HOME=str(home))
    return run(manager, typed, env=env).stdout


@pytest.mark.parametrize("fields", [
    "lab|box\nssh\nhost\n22\nme\n",
    "box\nssh\nho|st\n22\nme\n",
    "box\nssh\nhost\n22\nm|e\n",
    "box\nserial\nCOM|3\n9600\n",
])
def test_a_separator_is_refused(manager, tmp_path, fields):
    assert "cannot contain '|'" in session(manager, tmp_path, "a\n%sq\n" % fields)
    assert "No saved sessions." in session(manager, tmp_path, "q\n")


def test_a_session_survives_a_restart(manager, tmp_path):
    session(manager, tmp_path, "a\nlab box\nssh\nhost\n2200\nme\nq\n")
    out = session(manager, tmp_path, "1\nq\n")
    assert "CMD<ssh -p 2200 me@host>" in out
