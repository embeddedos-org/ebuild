# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
The ASCII column of eViewer must start in the same place on every row,
including a short last row.
"""
import tkinter as tk

import pytest

from tests.test_eviewer import _make_viewer


@pytest.mark.gui
@pytest.mark.parametrize("last_row_len", range(1, 16))
def test_ascii_column_lines_up_on_short_last_row(tk_root, last_row_len):
    v = _make_viewer(tk_root)
    v._data = b"A" * (16 + last_row_len)
    v._render()
    rows = v.hex_view.get("1.0", tk.END).splitlines()
    assert rows[1].index("│") == rows[0].index("│")
