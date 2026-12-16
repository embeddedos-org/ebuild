# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that eCal evaluates numbers typed with leading zeros."""
import pytest

from gui.apps.ecal import ECal


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("05+3", 8),
        ("007", 7),
        ("10-03*002", 4),
        ("-05", -5),
        ("(010)/5", 2),
        ("00.5+1", 1.5),
    ],
)
def test_leading_zeros_are_ignored(expression, expected):
    assert ECal._safe_eval(None, expression) == expected


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("0", 0),
        ("00", 0),
        ("0.05", 0.05),
        ("100+1.005", 101.005),
        ("1.0*10**02", 100.0),
        ("5e-07", 5e-07),
        ("3.00", 3.0),
    ],
)
def test_other_zeros_are_kept(expression, expected):
    assert ECal._safe_eval(None, expression) == pytest.approx(expected)
