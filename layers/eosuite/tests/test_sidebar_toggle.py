# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Tests that hiding and showing the sidebar keeps it left of the tabs."""
import types
from tkinter import ttk

import pytest

from gui.sidebar import Sidebar

pytestmark = pytest.mark.gui


@pytest.fixture
def layout(tk_root):
    """The sidebar, separator and notebook, packed as MainWindow packs them."""
    content = ttk.Frame(tk_root)
    sidebar = Sidebar(content, types.SimpleNamespace())
    sidebar.pack(side="left", fill="y")
    separator = ttk.Separator(content, orient="vertical")
    separator.pack(side="left", fill="y")
    notebook = ttk.Notebook(content)
    notebook.pack(fill="both", expand=True)
    yield types.SimpleNamespace(
        content=content, sidebar=sidebar, separator=separator, notebook=notebook
    )
    content.destroy()


def test_toggle_twice_restores_the_order(layout):
    before = layout.content.pack_slaves()
    layout.sidebar.toggle()
    assert layout.sidebar not in layout.content.pack_slaves()
    layout.sidebar.toggle()
    assert layout.content.pack_slaves() == before


def test_toggle_with_nothing_else_packed(layout):
    layout.separator.pack_forget()
    layout.notebook.pack_forget()
    layout.sidebar.toggle()
    layout.sidebar.toggle()
    assert layout.content.pack_slaves() == [layout.sidebar]
