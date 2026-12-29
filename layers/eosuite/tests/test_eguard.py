# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Unit tests for EGuard — Keep-awake utility toggle and state.
"""
import os
import sys
import time
from tkinter import ttk

import pytest


def _colors():
    return {
        "bg": "#1e1e1e", "fg": "#d4d4d4", "accent": "#0078d4",
        "sidebar_bg": "#252526", "toolbar_bg": "#2d2d2d",
        "tab_bg": "#2d2d2d", "tab_active": "#1e1e1e",
        "input_bg": "#3c3c3c", "input_fg": "#d4d4d4",
        "border": "#3c3c3c", "hover": "#094771",
        "button_bg": "#0e639c", "button_fg": "#ffffff",
        "status_bg": "#007acc", "status_fg": "#ffffff",
        "tree_bg": "#252526", "tree_fg": "#cccccc",
        "tree_select": "#094771", "menu_bg": "#2d2d2d",
        "menu_fg": "#cccccc", "terminal_bg": "#0c0c0c",
        "terminal_fg": "#cccccc",
    }


def _make_guard(tk_root):
    from gui.apps.eguard import EGuard
    return EGuard(tk_root, type("App", (), {
        "theme": type("T", (), {"colors": _colors()})(),
        "set_status": lambda self, t: None,
    })())


@pytest.fixture(autouse=True)
def keep_awake_log(tmp_path, monkeypatch):
    """Put stand-ins for the keep-awake tools on PATH. Returns the file they log to."""
    log = tmp_path / "log"
    log.write_text("")
    for tool in ("caffeinate", "systemd-inhibit"):
        script = tmp_path / tool
        script.write_text(f'#!/bin/sh\necho start >> "{log}"\ncat\necho stop >> "{log}"\n')
        script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    return log


@pytest.mark.gui
class TestEGuard:
    def test_initial_state_inactive(self, tk_root):
        g = _make_guard(tk_root)
        assert g._active is False

    def test_toggle_activates(self, tk_root):
        g = _make_guard(tk_root)
        g._toggle()
        assert g._active is True

    def test_toggle_deactivates(self, tk_root):
        g = _make_guard(tk_root)
        g._toggle()  # activate
        g._toggle()  # deactivate
        assert g._active is False

    def test_status_label_inactive(self, tk_root):
        g = _make_guard(tk_root)
        assert "Inactive" in g.status_label.cget("text")

    def test_status_label_active(self, tk_root):
        g = _make_guard(tk_root)
        g._toggle()
        assert "Active" in g.status_label.cget("text")

    def test_on_close_deactivates(self, tk_root):
        g = _make_guard(tk_root)
        g._active = True
        g.on_close()
        assert g._active is False

    def test_toggle_button_text_changes(self, tk_root):
        g = _make_guard(tk_root)
        assert "Activate" in g.toggle_btn.cget("text")
        g._toggle()
        assert "Deactivate" in g.toggle_btn.cget("text")

    def test_double_toggle_restores_button(self, tk_root):
        g = _make_guard(tk_root)
        g._toggle()
        g._toggle()
        assert "Activate" in g.toggle_btn.cget("text")


def _wait_for(root, condition):
    end = time.monotonic() + 5
    while not condition() and time.monotonic() < end:
        root.update()
        time.sleep(0.02)
    return condition()


@pytest.mark.gui
@pytest.mark.skipif(sys.platform == "win32", reason="Windows needs no separate tool")
class TestKeepAwakeTool:
    def test_runs_only_while_active(self, tk_root, keep_awake_log):
        g = _make_guard(tk_root)
        g._toggle()
        assert _wait_for(tk_root, lambda: keep_awake_log.read_text() == "start\n")
        g._activate()  # already active: must not start a second one
        g._toggle()
        assert _wait_for(tk_root, lambda: keep_awake_log.read_text() == "start\nstop\n")

    def test_stops_when_the_tab_is_destroyed(self, tk_root, keep_awake_log):
        g = _make_guard(tk_root)
        g._toggle()
        assert _wait_for(tk_root, lambda: keep_awake_log.read_text() == "start\n")
        g.destroy()
        assert _wait_for(tk_root, lambda: keep_awake_log.read_text() == "start\nstop\n")

    def test_stops_with_the_close_button_of_a_popped_out_tab(self, tk_root, keep_awake_log):
        from gui.split_manager import SplitManager
        notebook = ttk.Notebook(tk_root)
        g = _make_guard(notebook)
        notebook.add(g, text="eGuard")
        app = type("App", (), {"root": tk_root, "notebook": notebook})()
        g._toggle()
        assert _wait_for(tk_root, lambda: keep_awake_log.read_text() == "start\n")

        before = set(tk_root.winfo_children())
        SplitManager(tk_root, app)._popout_tab(notebook, 0)
        popup = next(w for w in tk_root.winfo_children()
                     if w not in before and w.winfo_class() == "Toplevel")
        toolbar = popup.winfo_children()[0]
        close = next(b for b in toolbar.winfo_children()
                     if b.winfo_class() == "TButton" and "Close" in b.cget("text"))
        close.invoke()

        assert _wait_for(tk_root, lambda: keep_awake_log.read_text() == "start\nstop\n")
        assert not popup.winfo_exists()

    def test_missing_tool_is_not_shown_as_active(self, tk_root, tmp_path, monkeypatch):
        monkeypatch.setenv("PATH", str(tmp_path / "empty"))
        g = _make_guard(tk_root)
        g._toggle()
        assert g.status_label.cget("text") == "Status: Not available"
        assert g._active is False

    def test_tool_that_fails_is_not_shown_as_active(self, tk_root, tmp_path):
        for tool in ("caffeinate", "systemd-inhibit"):
            (tmp_path / tool).write_text("#!/bin/sh\nexit 1\n")
        g = _make_guard(tk_root)
        g._toggle()
        assert _wait_for(tk_root, lambda: g.status_label.cget("text") == "Status: Not available")
        assert g._active is False
        assert "Activate" in g.toggle_btn.cget("text")
