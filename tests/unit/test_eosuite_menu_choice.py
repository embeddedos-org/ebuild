# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Only "0" leaves an EoSuite menu.

Every menu ran its input through atoi(), which returns 0 for an empty line or
a word as well as for "0" -- and 0 is Exit. Pressing Enter once too often at
the main menu, or typing "q", closed the whole program instead of reaching
the "Invalid option" branch.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

APPS = ["calculator", "timer", "snake", "notepad", "hex_viewer", "ssh_client",
        "serial_terminal", "session_manager", "eguard", "eweb", "ezip",
        "ecleaner", "evpn", "echat", "epaint", "eplay", "ebuffer",
        "econverter", "epdf"]


@pytest.fixture(scope="module")
def main_menu(tmp_path_factory):
    stubs = "".join(
        'void run_%s(void) { puts("RAN %s"); }\n' % (app, app) for app in APPS)
    return build(tmp_path_factory.mktemp("main"),
                 PRELUDE + stubs + '#include "main.c"\n')


@pytest.mark.parametrize("typed", ["\n", "help\n", "-1\n"])
def test_input_without_a_menu_number_does_not_exit(main_menu, typed):
    # The second line answers "Press Enter to continue"; 4 is Calculator.
    out = run(main_menu, typed + "\n4\n0\n").stdout
    assert "Invalid option" in out
    assert "RAN calculator" in out


def test_zero_still_exits(main_menu):
    assert "RAN" not in run(main_menu, "0\n4\n").stdout


@pytest.mark.parametrize("app, header", [
    ("ebuffer", "eBuffer - Clipboard"),
    ("ecleaner", "eCleaner - System"),
    ("econverter", "eConverter - File"),
    ("epdf", "ePdf - PDF Reader"),
    ("eplay", "ePlay - Media"),
    ("evpn", "eVPN - VPN"),
    ("ezip", "eZip - Archive"),
    ("eweb", "eWeb - Terminal"),
    ("echat", "eChat - IP Chat"),
])
def test_an_empty_line_stays_in_the_app_menu(tmp_path, app, header):
    binary = build(tmp_path, PRELUDE + '#include "%s.c"\n' % app
                   + "int main(void) { run_%s(); return 0; }\n" % app)
    assert run(binary, "\n0\n").stdout.count(header) == 2
