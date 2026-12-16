# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
EoSuite read-only text — Writing to text widgets that the user cannot edit.
"""
import contextlib


@contextlib.contextmanager
def editable(text):
    """Enable a disabled text widget while the program writes to it."""
    text.config(state="normal")
    try:
        yield
    finally:
        text.config(state="disabled")
