# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The terminal eWeb opens the address it is given while showing a page.

"u", "b" and typing an address each set the new URL and then fell through to
the start menu, which asked again and overwrote it. No link could be followed
and "back" never went back.
"""

import os
import re

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def eweb(tmp_path_factory):
    return build(tmp_path_factory.mktemp("eweb"), PRELUDE + r"""
#undef system
static int fake_curl(const char *cmd) {
    char path[600];
    const char *dir = "/tmp";
#ifdef _WIN32
    dir = getenv("TEMP");
#endif
    snprintf(path, sizeof(path), "%s/eweb_page.tmp", dir);
    if (strncmp(cmd, "curl", 4) != 0) { remove(path); return 0; }
    const char *url = strstr(cmd, "http");
    printf("FETCH %.*s\n", (int)strcspn(url, "\"'"), url);
    if (strstr(url, "broken")) return 1;
    FILE *f = fopen(path, "w");
    fputs("<p>page", f);
    fclose(f);
    return 0;
}
#define system(cmd) fake_curl(cmd)
#include "eweb.c"
int main(void) { run_eweb(); return 0; }
""")


def fetched(eweb, tmp_path, *typed):
    env = dict(os.environ, TEMP=str(tmp_path))
    out = run(eweb, "\n".join(typed) + "\n", env=env, timeout=20).stdout
    return re.findall(r"FETCH https?://(\S+)", out), out


def test_u_opens_the_address(eweb, tmp_path):
    assert fetched(eweb, tmp_path, "1", "u", "a.test", "q")[0] == [
        "example.com", "a.test"]


def test_an_address_typed_at_the_prompt_is_opened(eweb, tmp_path):
    assert fetched(eweb, tmp_path, "1", "a.test/x", "q")[0] == [
        "example.com", "a.test/x"]


def test_back_goes_all_the_way_back(eweb, tmp_path):
    pages = fetched(eweb, tmp_path, "1", "a.test", "b.test", "b", "b", "b", "q")[0]
    assert pages == ["example.com", "a.test", "b.test", "a.test", "example.com"]


def test_a_new_page_replaces_the_ones_gone_back_from(eweb, tmp_path):
    pages = fetched(eweb, tmp_path,
                    "1", "a.test", "b", "c.test", "b", "b", "q")[0]
    assert pages == ["example.com", "a.test", "example.com", "c.test",
                     "example.com"]


def test_a_host_that_starts_with_http_gets_a_scheme(eweb, tmp_path):
    out = fetched(eweb, tmp_path, "1", "httpbin.test", "q")[1]
    assert "FETCH https://httpbin.test" in out


def test_home_and_a_failed_load_return_to_the_menu(eweb, tmp_path):
    pages, out = fetched(eweb, tmp_path, "1", "h", "2", "broken.test", "", "0")
    assert pages == ["example.com", "en.wikipedia.org", "broken.test"]
    assert out.count("Quick links") == 3


def test_end_of_input_on_a_page_ends_the_app(eweb, tmp_path):
    assert fetched(eweb, tmp_path, "1")[0] == ["example.com"]
