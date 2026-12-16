# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A host or user name cannot add a command to EoSuite's ssh call.

The terminal SSH client, session manager and eVPN tunnel put both names into
a command for system() unquoted. A saved session is a line in sessions.cfg,
so one with the host "box&calc" ran calc when it was opened. A name starting
with "-" became an ssh option such as -oProxyCommand.
"""

import os
import re

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

APPS = {
    "ssh_client": "run_ssh_client",
    "session_manager": "run_session_manager",
    "evpn": "run_evpn",
}


@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    return {
        name: build(tmp_path_factory.mktemp(name), PRELUDE
                    + '#include "%s.c"\n' % name
                    + "int main(void) { %s(); return 0; }\n" % entry)
        for name, entry in APPS.items()}


def ssh_commands(apps, tmp_path, way, user, host):
    """The ssh commands run when connecting as ``user`` to ``host``."""
    target = "%s@%s" % (user, host) if user else host
    app, typed = {
        "quick": ("ssh_client", "1\n%s\n0\n" % target),
        "custom": ("ssh_client", "2\n%s\n%s\n22\n\ny\n0\n" % (host, user)),
        "session": ("session_manager", "1\nq\n"),
        "tunnel": ("evpn", "4\n%s\n%s\n1080\n\n0\n" % (host, user)),
    }[way]
    # sessions.cfg is read from APPDATA on Windows and from HOME elsewhere.
    for folder in (tmp_path / "EOSUITE", tmp_path / ".config" / "EOSUITE"):
        folder.mkdir(parents=True)
        (folder / "sessions.cfg").write_text(
            "name|ssh|%s|22|%s||0\n" % (host, user))
    env = dict(os.environ, APPDATA=str(tmp_path), HOME=str(tmp_path))
    out = run(apps[app], typed, env=env).stdout
    return re.findall(r"CMD<(ssh .*)>", out), out


WAYS = ["quick", "custom", "session", "tunnel"]


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("user, host", [
    ("me", "box&echo hacked"),
    ("me", "box;id"),
    ("me", "$(id)"),
    ("x&id", "box"),
    ("", "-oProxyCommand=calc"),
    ("-oProxyCommand=calc", "box"),
])
def test_an_unsafe_name_is_refused(apps, tmp_path, way, user, host):
    commands, out = ssh_commands(apps, tmp_path, way, user, host)
    assert commands == []
    assert "Invalid host or user name" in out


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("user, host, destination", [
    ("me", "box-1.example_net", "me@box-1.example_net"),
    ("first.last+x", "10.0.0.5", "first.last+x@10.0.0.5"),
    # ssh answers "@box" with its usage text; the tunnel used to send that.
    ("", "box", "box"),
])
def test_a_normal_destination(apps, tmp_path, way, user, host, destination):
    expected = ("ssh -D 1080 -C -N " if way == "tunnel" else "ssh -p 22 ")
    assert ssh_commands(apps, tmp_path, way, user, host)[0] == [
        expected + destination]
