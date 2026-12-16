# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Output names in ePdf and eConverter are safe for long and dotted paths.

The name was built with strncpy(), which leaves out the terminator when the
input fills the buffer. For a path of about 500 characters strrchr() and
strcat() then ran on into whatever followed on the stack. And the last dot of
the whole path was taken as the extension, also when it was in a folder name.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler

# Typed input ({0} is the path) and the suffix of the output file.
SIGN = ("epdf", "3\n{0}\n3\nc.pem\nk.pem\n\n0\n", "_signed.pdf")
EXTRACT = ("epdf", "5\n{0}\n2\n1-3\n\n0\n", "_extract.pdf")
TEXT = ("epdf", "6\n{0}\n1\n\n0\n", ".txt")
DOCUMENT = ("econverter", "2\n{0}\n4\n\n0\n", ".html")


# Leaves the stack without zeros, so that a missing terminator shows every time
# and not only when the stack happens to hold none. (GCC 12 has an option for
# this, -ftrivial-auto-var-init, but GCC 11 rejects it.)
FILL_STACK = """
static __attribute__((noinline)) void fill_stack(void) {
    volatile char used[65536];
    for (size_t i = 0; i < sizeof(used); i++) used[i] = 'x';
}
"""


@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    return {
        app: build(tmp_path_factory.mktemp(app), PRELUDE
                   + '#include "%s.c"\n' % app
                   + FILL_STACK
                   + "int main(void) { fill_stack(); run_%s(); return 0; }\n" % app)
        for app in ("epdf", "econverter")}


def command(apps, job, path):
    app, typed, _ = job
    result = run(apps[app], typed.format(path))
    assert result.returncode == 0
    return result.stdout.split("CMD<")[1].split(">\n")[0]


@pytest.mark.parametrize("job", [SIGN, EXTRACT, TEXT, DOCUMENT],
                         ids=["sign", "extract", "text", "document"])
def test_a_path_that_fills_the_buffer(apps, job):
    """The output name is the start of the path and then the whole suffix."""
    out = command(apps, job, "d" * 506 + ".pdf")
    names = out.replace("'", '"').split('"')
    written = [n for n in names if n.endswith(job[2])]
    assert written
    stem = written[0][:-len(job[2])]
    assert len(stem) > 480 and set(stem) == {"d"}


@pytest.mark.parametrize("job", [SIGN, EXTRACT, TEXT, DOCUMENT],
                         ids=["sign", "extract", "text", "document"])
@pytest.mark.parametrize("path, stem", [
    ("my.docs/report", "my.docs/report"),
    ("../report", "../report"),
    ("my.docs/report.v2.pdf", "my.docs/report.v2"),
    ("report.pdf", "report"),
])
def test_the_extension_is_that_of_the_file(apps, job, path, stem):
    out = command(apps, job, path).replace("'", '"')
    assert '"%s%s"' % (stem, job[2]) in out
