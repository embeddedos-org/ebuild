"""Regression test: PDF stream /Length must reflect byte length, not character count.

Non-ASCII text (e.g. "café") has more bytes than characters in UTF-8.
Using len(str) instead of len(str.encode()) produces a /Length that is too
short, causing PDF readers to truncate the stream or reject the file.
"""

import os
import re
import tempfile
import textwrap


def _extract_stream_lengths(pdf_bytes):
    """Return pairs of (declared /Length, actual stream byte count)."""
    text = pdf_bytes.decode("latin-1")
    pairs = []
    for m in re.finditer(r"/Length\s+(\d+)\s*>>\s*\nstream\n", text):
        declared = int(m.group(1))
        stream_start = m.end()
        end_marker = text.index("\nendstream", stream_start)
        actual = end_marker - stream_start
        pairs.append((declared, actual))
    return pairs


def _build_pdf(text, output_path, title="test"):
    """Reproduce the _text_to_pdf_file logic from econverter.py."""
    src_path = os.path.normpath(os.path.join(
        os.path.dirname(__file__), os.pardir, os.pardir,
        "layers", "eosuite", "gui", "apps", "econverter.py",
    ))
    with open(src_path, encoding="utf-8") as f:
        source = f.read()

    # Extract just the _text_to_pdf_file method body by finding it in source
    # and running it in an isolated namespace that doesn't import tkinter.
    start = source.index("    def _text_to_pdf_file(self, text, output_path, title=")
    # Find the next method at the same indent level (4 spaces)
    next_def = source.index("\n    def ", start + 1)
    method_source = source[start:next_def]
    # Dedent and wrap as a standalone function (drop self parameter)
    method_source = textwrap.dedent(method_source)
    method_source = method_source.replace(
        "def _text_to_pdf_file(self, text, output_path, title=",
        "def _text_to_pdf_file(text, output_path, title=",
    )

    ns = {"__builtins__": __builtins__}
    exec(compile(method_source, src_path, "exec"), ns)
    ns["_text_to_pdf_file"](text, output_path, title)


def test_pdf_length_matches_bytes_for_non_ascii():
    """The /Length value in each stream must equal the stream's byte count."""
    non_ascii_text = "café résumé naïve —�ñ"
    assert len(non_ascii_text) != len(non_ascii_text.encode()), \
        "test precondition: text must have different str/byte lengths"

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        _build_pdf(non_ascii_text, tmp_path)
        with open(tmp_path, "rb") as f:
            pdf_bytes = f.read()

        pairs = _extract_stream_lengths(pdf_bytes)
        assert pairs, "no streams found in generated PDF"

        for declared, actual in pairs:
            assert declared == actual, (
                f"/Length declares {declared} but stream is {actual} bytes; "
                f"string len was probably used instead of byte len"
            )
    finally:
        os.unlink(tmp_path)
