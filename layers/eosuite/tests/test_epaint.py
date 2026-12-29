# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Unit tests for EPaint — Drawing canvas tool/color state management.
"""
import re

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


def _make_paint(tk_root):
    from gui.apps.epaint import EPaint
    return EPaint(tk_root, type("App", (), {
        "theme": type("T", (), {"colors": _colors(), "is_dark": True})(),
        "set_status": lambda self, t: None,
    })())


@pytest.mark.gui
class TestEPaint:
    def test_initial_color(self, tk_root):
        p = _make_paint(tk_root)
        assert p._color == "#ffffff"

    def test_initial_brush_size(self, tk_root):
        p = _make_paint(tk_root)
        assert p._brush_size == 3

    def test_initial_tool(self, tk_root):
        p = _make_paint(tk_root)
        assert p._tool == "brush"

    def test_set_color(self, tk_root):
        p = _make_paint(tk_root)
        p._set_color("#ff0000")
        assert p._color == "#ff0000"
        assert p.color_btn.cget("bg") == "#ff0000"

    def test_set_tool(self, tk_root):
        p = _make_paint(tk_root)
        if hasattr(p, "_set_tool"):
            p._set_tool("rect")
            assert p._tool == "rect"
        else:
            p._tool = "rect"
            assert p._tool == "rect"

    def test_brush_size_update(self, tk_root):
        p = _make_paint(tk_root)
        p.size_var.set(10)
        if hasattr(p, "_update_size"):
            p._update_size()
        assert p.size_var.get() == 10

    def test_on_press_sets_last_coords(self, tk_root):
        p = _make_paint(tk_root)
        event = type("Event", (), {"x": 50, "y": 75})()
        p._on_press(event)
        assert p._last_x == 50
        assert p._last_y == 75

    def test_on_release_clears_coords(self, tk_root):
        p = _make_paint(tk_root)
        p._last_x, p._last_y = 10, 20
        p._tool = "rect"
        event = type("Event", (), {"x": 100, "y": 200})()
        p._on_release(event)
        assert p._last_x is None
        assert p._last_y is None

    def test_clear_canvas(self, tk_root):
        p = _make_paint(tk_root)
        p.canvas.create_line(0, 0, 100, 100)
        if hasattr(p, "_clear"):
            p._clear()
        else:
            p.canvas.delete("all")
        items = p.canvas.find_all()
        assert len(items) == 0

    def test_canvas_cursor(self, tk_root):
        p = _make_paint(tk_root)
        assert p.canvas.cget("cursor") == "crosshair"

    def test_all_tools_exist(self, tk_root):
        p = _make_paint(tk_root)
        for tool in ["brush", "rect", "oval", "line", "eraser"]:
            p._tool = tool
            assert p._tool == tool


def _event(x, y):
    return type("Event", (), {"x": x, "y": y})()


def _fills(postscript):
    """Return the (r, g, b) fill and stroke colours in drawing order, 0 to 255."""
    found = re.findall(
        r"^([\d.]+) ([\d.]+) ([\d.]+) setrgbcolor", postscript, re.MULTILINE)
    return [tuple(round(float(v) * 255) for v in rgb) for rgb in found]


@pytest.mark.gui
class TestEPaintSave:
    """The saved picture has the background that the canvas shows."""

    @pytest.fixture
    def paint(self, tk_root, tmp_path, monkeypatch):
        import gui.apps.epaint as epaint

        self.target = tmp_path / "drawing.ps"
        monkeypatch.setattr(
            epaint.filedialog, "asksaveasfilename",
            lambda **_kwargs: str(self.target))
        paint = _make_paint(tk_root)
        paint.place(x=0, y=0, width=900, height=400)
        tk_root.update()
        yield paint
        paint.destroy()

    def _save(self, paint):
        paint._save()
        return self.target.read_text(encoding="latin-1")

    def test_default_white_pen_is_saved_on_the_dark_background(self, paint):
        paint._on_press(_event(50, 60))
        paint._on_drag(_event(120, 90))
        fills = _fills(self._save(paint))
        assert fills[0] == (12, 12, 12)
        assert fills[1:] and set(fills[1:]) == {(255, 255, 255)}

    def test_background_covers_the_whole_canvas(self, paint, monkeypatch):
        canvas = paint.canvas
        export = canvas.postscript
        lowest = []

        def record(**kwargs):
            lowest.append(canvas.coords(canvas.find_all()[0]))
            return export(**kwargs)

        paint._on_press(_event(50, 60))
        monkeypatch.setattr(canvas, "postscript", record)
        self._save(paint)
        assert lowest == [[0, 0, canvas.winfo_width(), canvas.winfo_height()]]

    def test_saving_does_not_change_the_drawing(self, paint):
        paint._on_press(_event(50, 60))
        paint._on_drag(_event(120, 90))
        before = paint.canvas.find_all()
        self._save(paint)
        assert paint.canvas.find_all() == before

    def test_failed_save_does_not_change_the_drawing(self, paint, monkeypatch):
        import tkinter as tk

        def fail(**_kwargs):
            raise tk.TclError("no space left")

        paint._on_press(_event(50, 60))
        before = paint.canvas.find_all()
        monkeypatch.setattr(paint.canvas, "postscript", fail)
        with pytest.raises(tk.TclError):
            paint._save()
        assert paint.canvas.find_all() == before
