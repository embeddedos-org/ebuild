# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The EoSuite terminal calculator accepts a sign wherever a number may start.

A sign was only recognised when the character directly before it was an
operator, so "3 * -2" and "5 - -3" were "invalid expression" while "3*-2"
worked, and a sign in front of a parenthesis was refused everywhere.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def calculator(tmp_path_factory):
    return build(tmp_path_factory.mktemp("calc"), PRELUDE + r"""
#include "calculator.c"
int main(int argc, char **argv) {
    double result;
    if (!evaluate(argv[1], &result)) puts("error");
    else printf("%.10g\n", result);
    return 0;
}
""")


@pytest.mark.parametrize("expression, expected", [
    ("3 * -2", "-6"),
    ("5 - -3", "8"),
    (" -4", "-4"),
    ("2 ^ -1", "0.5"),
    ("( -3 )", "-3"),
    ("-(2+3)", "-5"),
    ("+(2+3)", "5"),
    ("2*-(3)", "-6"),
    ("8/-(2)/2", "-2"),
    ("2^-(1)", "0.5"),
    ("1 - -(2+3) * 2", "11"),
    ("-(1+1)-(2)", "-4"),
])
def test_a_sign_after_a_space_or_before_a_group(calculator, expression, expected):
    assert run(calculator, args=[expression]).stdout.strip() == expected


@pytest.mark.parametrize("expression, expected", [
    ("3*-2", "-6"), ("5-3", "2"), ("5 -3", "2"), ("2+3*4", "14"),
    ("2^3^2", "512"), ("(1+2)*3", "9"), ("-2^2", "4"),
    ("--3", "error"), ("-(2", "error"), ("3 4", "error"),
])
def test_other_expressions_are_unchanged(calculator, expression, expected):
    assert run(calculator, args=[expression]).stdout.strip() == expected
