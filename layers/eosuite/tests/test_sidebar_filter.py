# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that the sidebar filter hides sessions without losing them."""
import types

import pytest

from gui.sidebar import Sidebar

pytestmark = pytest.mark.gui


@pytest.fixture
def sidebar(tk_root):
    bar = Sidebar(tk_root, types.SimpleNamespace())
    for name in ("alpha", "beta", "gamma"):
        bar.add_ssh_session(name, f"ssh {name}")
    bar.add_serial_session("alpha board", "COM3")
    return bar


def _names(bar, category):
    return [
        bar.tree.item(row, "text").split(" ", 1)[1]
        for row in bar.tree.get_children(category)
    ]


def test_filter_shows_only_matches(sidebar):
    sidebar.search_var.set("alp")
    assert _names(sidebar, sidebar.cat_ssh) == ["alpha"]
    assert _names(sidebar, sidebar.cat_serial) == ["alpha board"]


def test_clearing_the_filter_restores_every_session_in_order(sidebar):
    sidebar.search_var.set("alp")
    sidebar.search_var.set("")
    assert _names(sidebar, sidebar.cat_ssh) == ["alpha", "beta", "gamma"]


def test_changing_the_filter_finds_sessions_hidden_by_the_last_one(sidebar):
    sidebar.search_var.set("alp")
    sidebar.search_var.set("gam")
    assert _names(sidebar, sidebar.cat_ssh) == ["gamma"]


def test_clear_sessions_also_removes_hidden_ones(sidebar):
    sidebar.search_var.set("alp")
    sidebar.clear_sessions()
    sidebar.search_var.set("")
    assert _names(sidebar, sidebar.cat_ssh) == []
