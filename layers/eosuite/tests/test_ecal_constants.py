# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that a constant or the memory after a number multiplies it."""
import math
import types

import pytest

from gui.apps.ecal import ECal
from gui.styles import DARK

pytestmark = pytest.mark.gui


def _app(**extra):
    return types.SimpleNamespace(
        theme=types.SimpleNamespace(colors=dict(DARK), is_dark=True),
        set_status=lambda text: None,
        **extra,
    )


@pytest.fixture
def cal(tk_root):
    return ECal(tk_root, _app())


def _press(cal, *keys):
    for key in keys:
        cal._sci_press(key)
    return float(cal.sci_result.get())


@pytest.mark.parametrize("key, value", [("π", math.pi), ("e", math.e)])
def test_constant_after_a_number(cal, key, value):
    assert _press(cal, "2", key, "=") == pytest.approx(2 * value)


@pytest.mark.parametrize("key, value", [("π", math.pi), ("e", math.e)])
def test_constant_after_a_bracket(cal, key, value):
    assert _press(cal, "(", "1", "+", "1", ")", key, "=") == pytest.approx(2 * value)


@pytest.mark.parametrize("key, value", [("π", math.pi), ("e", math.e)])
def test_constant_after_an_operator_or_alone(cal, key, value):
    assert _press(cal, "2", "+", key, "=") == pytest.approx(2 + value)
    assert _press(cal, key, "=") == pytest.approx(value)


def test_memory_after_a_number(cal):
    cal.sci_memory = 10.0
    assert _press(cal, "5", "MR", "=") == 50
    assert _press(cal, "5", "-", "MR", "=") == -5
