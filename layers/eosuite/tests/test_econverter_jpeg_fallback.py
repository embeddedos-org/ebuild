# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
Tests that eConverter turns a JPEG into a PDF when Pillow is not installed.

Image → PDF falls back to a built-in converter without Pillow, and for a
JPEG that called a method the class did not have, so no PDF was written.

econverter.py is loaded against a small stand-in for tkinter, so these run
without a display (and without tkinter installed).
"""

import base64
import importlib.util
import os
import re
import sys
import types
from unittest import mock

import pytest

_ECONVERTER = os.path.join(
    os.path.dirname(__file__), "..", "gui", "apps", "econverter.py"
)
IMAGE_TO_PDF = "_image_to_pdf"

# 8×6 pixel pictures saved as JPEG (quality 60).
JPEGS = {
    "rgb": (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcg"
    "LikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYV"
    "FSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09P"
    "T09PT0//wAARCAAGAAgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQF"
    "BgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEI"
    "I0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNk"
    "ZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLD"
    "xMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEB"
    "AQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJB"
    "UQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZH"
    "SElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaan"
    "qKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oA"
    "DAMBAAIRAxEAPwDMVQvSiiivOqVJVJc03dn01OnGnFRgrI//2Q=="
    ),
    "grey": (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcg"
    "LikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//wAALCAAGAAgBAREA"
    "/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQA"
    "AAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJico"
    "KSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKT"
    "lJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo"
    "6erx8vP09fb3+Pn6/9oACAEBAAA/AMxVC9K//9k="
    ),
    "progressive": (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcg"
    "LikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYV"
    "FSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09P"
    "T09PT0//wgARCAAGAAgDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAT/xAAV"
    "AQEBAAAAAAAAAAAAAAAAAAAEBf/aAAwDAQACEAMQAAABlBqf/8QAFBABAAAAAAAAAAAA"
    "AAAAAAAAAP/aAAgBAQABBQJ//8QAFxEAAwEAAAAAAAAAAAAAAAAAAAECEf/aAAgBAwEB"
    "PwGZUrEf/8QAFxEAAwEAAAAAAAAAAAAAAAAAAAECEf/aAAgBAgEBPwGqdPWf/8QAFBAB"
    "AAAAAAAAAAAAAAAAAAAAAP/aAAgBAQAGPwJ//8QAFhABAQEAAAAAAAAAAAAAAAAAAQAR"
    "/9oACAEBAAE/IQy//9oADAMBAAIAAwAAABD7/8QAFhEBAQEAAAAAAAAAAAAAAAAAAQAR"
    "/9oACAEDAQE/EAA4X//EABYRAQEBAAAAAAAAAAAAAAAAABEAAf/aAAgBAgEBPxBAu3//"
    "xAAWEAADAAAAAAAAAAAAAAAAAAAAATH/2gAIAQEAAT8QRB//2Q=="
    ),
    "cmyk": (
    "/9j/7gAOQWRvYmUAZAAAAAAA/9sAQwANCQoLCggNCwoLDg4NDxMgFRMSEhMnHB4XIC4p"
    "MTAuKS0sMzpKPjM2RjcsLUBXQUZMTlJTUjI+WmFaUGBKUVJP/8AAFAgABgAIBEMRAE0R"
    "AFkRAEsRAP/EAB8AAAEFAQEBAQEBAAAAAAAAAAABAgMEBQYHCAkKC//EALUQAAIBAwMC"
    "BAMFBQQEAAABfQECAwAEEQUSITFBBhNRYQcicRQygZGhCCNCscEVUtHwJDNicoIJChYX"
    "GBkaJSYnKCkqNDU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6g4SF"
    "hoeIiYqSk5SVlpeYmZqio6Slpqeoqaqys7S1tre4ubrCw8TFxsfIycrS09TV1tfY2drh"
    "4uPk5ebn6Onq8fLz9PX29/j5+v/aAA4EQwBNAFkASwAAPwDZ0XQ7XRfO+yyTP523d5hB"
    "xjOMYA9a5mWVpcbgOPSue1vXrvW/I+1xwp5O7b5SkZzjOck+lenV/9k="
    ),
}
COLOUR_SPACE = {
    "rgb": b"/DeviceRGB",
    "grey": b"/DeviceGray",
    "progressive": b"/DeviceRGB",
    "cmyk": b"/DeviceCMYK",
}


def _jpeg(kind="rgb"):
    return base64.b64decode(JPEGS[kind])


class _Frame:
    def __init__(self, *args, **kwargs):
        pass


class _Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class _Preview:
    """The Output / Preview box: keeps the text the app writes to it."""

    def __init__(self):
        self.text = ""

    def insert(self, index, text):
        self.text += text

    def delete(self, first, last=None):
        self.text = ""

    def see(self, index):
        pass


@pytest.fixture
def conv():
    tkinter = types.ModuleType("tkinter")
    tkinter.END = "end"
    ttk = types.ModuleType("tkinter.ttk")
    ttk.Frame = _Frame
    filedialog = types.ModuleType("tkinter.filedialog")
    messagebox = types.ModuleType("tkinter.messagebox")
    messagebox.showerror = mock.Mock()
    tkinter.ttk, tkinter.filedialog, tkinter.messagebox = ttk, filedialog, messagebox
    stubs = {
        "tkinter": tkinter,
        "tkinter.ttk": ttk,
        "tkinter.filedialog": filedialog,
        "tkinter.messagebox": messagebox,
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            "econverter_jpeg_fallback", _ECONVERTER
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    conv = module.EConverter.__new__(module.EConverter)
    conv.app = mock.Mock()
    conv.preview = _Preview()
    conv.src_var = _Var()
    conv.out_var = _Var("Auto (same folder)")
    conv.conv_var = _Var()
    conv.dialogs = filedialog
    yield conv
    messagebox.showerror.assert_not_called()


def _convert(conv, source):
    """Browse for the picture, pick Image → PDF, press Convert Now, no Pillow."""
    label = next(c[0] for c in conv.CONVERSIONS if c[1] == IMAGE_TO_PDF)
    conv.conv_var.set(label)
    conv.dialogs.askopenfilename = lambda **kwargs: str(source)
    conv._browse()
    # None in sys.modules makes "from PIL import Image" raise ImportError.
    with mock.patch.dict(sys.modules, {"PIL": None}):
        conv._convert()


def _picture(folder, data, name="photo.jpg"):
    path = folder / name
    path.write_bytes(data)
    return path


def _objects(pdf):
    """The numbered objects of a PDF, found through its cross-reference table."""
    start = int(re.search(rb"startxref\n(\d+)\n%%EOF\n$", pdf).group(1))
    assert pdf[start:start + 5] == b"xref\n"
    count = int(re.match(rb"xref\n0 (\d+)\n", pdf[start:]).group(1))
    entries = re.findall(rb"(\d{10}) (\d{5}) ([nf]) \n", pdf[start:])
    assert len(entries) == count
    assert entries[0] == (b"0000000000", b"65535", b"f")
    objects = {}
    for number, (offset, _generation, kind) in enumerate(entries[1:], start=1):
        assert kind == b"n"
        head = b"%d 0 obj\n" % number
        assert pdf[int(offset):int(offset) + len(head)] == head
        end = pdf.index(b"\nendobj\n", int(offset))
        objects[number] = pdf[int(offset) + len(head):end]
    return objects


def _image(pdf):
    """The (dictionary, data) of the PDF's image object."""
    found = [o for o in _objects(pdf).values() if b"/Subtype /Image" in o]
    assert len(found) == 1
    dictionary, data = found[0].split(b"\nstream\n", 1)
    assert data.endswith(b"\nendstream")
    return dictionary, data[:-len(b"\nendstream")]


def test_jpeg_becomes_a_pdf_without_pillow(conv, tmp_path):
    source = _picture(tmp_path, _jpeg())
    _convert(conv, source)
    pdf = tmp_path / "photo.pdf"
    assert pdf.exists()
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert conv.out_var.get() == str(pdf)
    assert f"✅ Image → PDF: {pdf}" in conv.preview.text
    assert "Size: 8×6" in conv.preview.text
    assert "Error" not in conv.preview.text


@pytest.mark.parametrize("kind", sorted(JPEGS))
def test_pdf_holds_the_picture(conv, tmp_path, kind):
    jpeg = _jpeg(kind)
    _convert(conv, _picture(tmp_path, jpeg))
    dictionary, data = _image((tmp_path / "photo.pdf").read_bytes())
    assert data == jpeg
    assert b"/Length %d " % len(jpeg) in dictionary
    assert b"/Filter /DCTDecode" in dictionary
    assert b"/Width 8 /Height 6 " in dictionary
    assert b"/BitsPerComponent 8 " in dictionary
    assert b"/ColorSpace %s " % COLOUR_SPACE[kind] in dictionary
    # Adobe's CMYK JPEG files hold inverted values; the others need no /Decode.
    assert (b"/Decode [1 0 1 0 1 0 1 0]" in dictionary) == (kind == "cmyk")


def test_page_draws_the_picture_at_150_pixels_per_inch(conv, tmp_path):
    _convert(conv, _picture(tmp_path, _jpeg()))
    objects = _objects((tmp_path / "photo.pdf").read_bytes())
    assert len(objects) == 5
    assert b"/Type /Catalog /Pages 2 0 R" in objects[1]
    assert b"/Kids [3 0 R] /Count 1" in objects[2]
    # 8×6 pixels at 150 per inch, in points (1/72 inch).
    assert b"/MediaBox [0 0 3.84 2.88]" in objects[3]
    assert b"/Contents 4 0 R" in objects[3]
    assert b"/XObject << /Im0 5 0 R >>" in objects[3]
    assert b"q 3.84 0 0 2.88 0 0 cm /Im0 Do Q" in objects[4]


def test_jpeg_extension_in_capitals(conv, tmp_path):
    _convert(conv, _picture(tmp_path, _jpeg(), "SCAN.JPEG"))
    assert (tmp_path / "SCAN.pdf").exists()


def test_size_inside_an_embedded_thumbnail_is_not_used(conv, tmp_path):
    jpeg = _jpeg()
    # An Exif-style block ahead of the picture, holding a 99×77 frame header.
    inner = b"Exif\x00\x00\xff\xc0\x00\x11\x08\x00\x4d\x00\x63\x03" + bytes(9)
    block = b"\xff\xe1" + (len(inner) + 2).to_bytes(2, "big") + inner
    _convert(conv, _picture(tmp_path, jpeg[:2] + block + jpeg[2:]))
    dictionary, _data = _image((tmp_path / "photo.pdf").read_bytes())
    assert b"/Width 8 /Height 6 " in dictionary


def test_file_that_is_not_a_jpeg_is_reported(conv, tmp_path):
    source = _picture(tmp_path, b"\x89PNG\r\n\x1a\n" + bytes(40))
    _convert(conv, source)
    assert "Error: the file is not a JPEG image" in conv.preview.text
    assert "✅" not in conv.preview.text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["photo.jpg"]


def test_jpeg_a_pdf_cannot_hold_is_reported(conv, tmp_path):
    # The same picture marked as lossless JPEG, which PDF readers do not decode.
    jpeg = _jpeg().replace(b"\xff\xc0", b"\xff\xc3", 1)
    _convert(conv, _picture(tmp_path, jpeg))
    assert "cannot read this kind of JPEG" in conv.preview.text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["photo.jpg"]


def test_jpeg_cut_off_before_the_picture_is_reported(conv, tmp_path):
    jpeg = _jpeg()
    # The frame header and the 17 bytes after its marker; no scan follows.
    cut = jpeg[:jpeg.index(b"\xff\xc0") + 19]
    _convert(conv, _picture(tmp_path, cut))
    assert "Error: the JPEG file has no picture data" in conv.preview.text
    assert "✅" not in conv.preview.text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["photo.jpg"]


def test_scan_marker_inside_a_comment_is_not_a_picture(conv, tmp_path):
    jpeg = _jpeg()
    # The scan is replaced by a comment that happens to hold its marker bytes.
    note = b"note \xff\xda note"
    comment = b"\xff\xfe" + (len(note) + 2).to_bytes(2, "big") + note
    _convert(conv, _picture(
        tmp_path, jpeg[:jpeg.index(b"\xff\xda")] + comment + b"\xff\xd9"))
    assert "Error: the JPEG file has no picture data" in conv.preview.text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["photo.jpg"]


@pytest.mark.parametrize("name", ["photo.jfif", "photo.jpe"])
def test_jpeg_with_another_extension(conv, tmp_path, name):
    jpeg = _jpeg()
    _convert(conv, _picture(tmp_path, jpeg, name))
    _dictionary, data = _image((tmp_path / "photo.pdf").read_bytes())
    assert data == jpeg


def test_existing_part_file_is_left_alone(conv, tmp_path):
    mine = tmp_path / "photo.pdf.part"
    mine.write_bytes(b"an unfinished download")
    _convert(conv, _picture(tmp_path, _jpeg()))
    assert mine.read_bytes() == b"an unfinished download"
    assert "Error: " in conv.preview.text
    assert "✅" not in conv.preview.text
    assert not (tmp_path / "photo.pdf").exists()


def test_read_only_part_file_is_left_alone(conv, tmp_path):
    mine = tmp_path / "photo.pdf.part"
    mine.write_bytes(b"keep me")
    mine.chmod(0o444)
    _convert(conv, _picture(tmp_path, _jpeg()))
    assert mine.read_bytes() == b"keep me"
    assert "Error: " in conv.preview.text
    assert not (tmp_path / "photo.pdf").exists()


def test_link_named_like_the_part_file_is_not_written_through(conv, tmp_path):
    other = tmp_path / "notes.txt"
    other.write_bytes(b"my notes")
    link = tmp_path / "photo.pdf.part"
    try:
        link.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip("cannot make a symbolic link here")
    _convert(conv, _picture(tmp_path, _jpeg()))
    assert other.read_bytes() == b"my notes"
    assert link.is_symlink()
    assert "Error: " in conv.preview.text
    assert not (tmp_path / "photo.pdf").exists()


def test_earlier_pdf_survives_a_picture_that_fails(conv, tmp_path):
    source = _picture(tmp_path, _jpeg())
    _convert(conv, source)
    good = (tmp_path / "photo.pdf").read_bytes()
    source.write_bytes(b"not a picture")
    _convert(conv, source)
    assert (tmp_path / "photo.pdf").read_bytes() == good
    assert sorted(p.name for p in tmp_path.iterdir()) == ["photo.jpg", "photo.pdf"]


def test_other_pictures_still_ask_for_pillow(conv, tmp_path):
    _convert(conv, _picture(tmp_path, b"\x89PNG\r\n\x1a\n" + bytes(40), "shot.png"))
    assert "Built-in converter supports JPEG only." in conv.preview.text
    assert not (tmp_path / "shot.pdf").exists()
