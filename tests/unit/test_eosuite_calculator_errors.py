# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The EoSuite terminal calculator reports what it cannot evaluate.

It printed a number instead: "5*" was 0, "5-" was -5 (a missing operand read
as 0 from an empty stack), "3+4)" was 7, and "1/0" was 0.
"""

import pytest

from tests.eosuite_c import PRELUDE, build, needs_c_compiler, run

pytestmark = needs_c_compiler


@pytest.fixture(scope="module")
def calculator(tmp_path_factory):
    return build(tmp_path_factory.mktemp("calc"), PRELUDE
                 + '#include "calculator.c"\n'
                 + "int main(void) { run_calculator(); return 0; }\n")


def answer(calculator, *lines):
    out = run(calculator, "\n".join(lines) + "\nquit\n").stdout
    return out.split("calc> ")[len(lines)].strip()


@pytest.mark.parametrize("expression", [
    "5*", "5-", "5+", "(1+)*2", "2+()", "3+4)", "2)", ")",
    "1/0", "7%0", "1/(2-2)", "(1/0)+2", "1/0*3",
])
def test_an_expression_without_a_value_is_an_error(calculator, expression):
    assert answer(calculator, expression) == "Error: invalid expression"


def test_a_failed_expression_does_not_replace_ans(calculator):
    assert answer(calculator, "6*7", "1/0", "ans") == "= 42"


@pytest.mark.parametrize("expression, expected", [
    ("1/4", "= 0.25"), ("0/5", "= 0"), ("7%4", "= 3"), ("((2))", "= 2"),
    ("(1+2)*(3-1)", "= 6"), ("2^3^2", "= 512"), ("3*-2", "= -6"),
])
def test_valid_expressions_are_unchanged(calculator, expression, expected):
    assert answer(calculator, expression) == expected
