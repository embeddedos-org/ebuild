# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Fast YAML loading that keeps PyYAML's pure-Python results and errors.

``yaml.SafeLoader`` scans and parses in pure Python, which dominates the
cost of loading a large ``build.yaml`` or scanning a recipe index of a
thousand files. ``yaml.CSafeLoader`` does the same work in libyaml and is
several times faster, but it is only present when PyYAML was built with
libyaml, and the two scanners do not agree on every input:

* libyaml accepts a tab inside a plain scalar (``core: mips3<TAB>2r2``)
  that the pure-Python scanner rejects, and the two treat some non-ASCII
  line breaks and control characters differently;
* inside a flow collection the pure-Python scanner ends a plain scalar at
  ``?`` and rejects ``{bus? : apb}`` or ``[us? b]``, which libyaml accepts;
* a block scalar header followed directly by a comment (``|#note``) is an
  error to the pure-Python scanner only;
* libyaml words its errors differently.

Both loaders share the same Python constructor and resolver, so where the
scanners agree they construct the same objects and node tags. libyaml is
therefore used only for documents of printable ASCII and line breaks with
neither of those constructs, where differential fuzzing found no
disagreement, and only
for its result: a document libyaml rejects is loaded again with the
pure-Python loader, which raises exactly the error it always raised.
Everything else goes straight to the pure-Python loader, as before.
"""

from __future__ import annotations

import re
from typing import Any, Tuple

import yaml

#: libyaml-backed loader when available, else the pure-Python one.
FastSafeLoader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

#: Documents the two scanners may disagree on, left to the pure-Python
#: loader: anything other than printable ASCII and line breaks (tabs,
#: control characters, all non-ASCII text), any ``?`` (flow context), and
#: a block scalar indicator run straight into a comment (``|#``, ``>-#``).
_NOT_PLAIN_ASCII = re.compile(r"[^\n\r\x20-\x3e\x40-\x7e]|[|>][-+0-9]*#")


def _load(loader_cls: Any, stream: Any) -> Tuple[Any, Any]:
    # The steps yaml.safe_load() takes, keeping the root node as well.
    loader = loader_cls(stream)
    try:
        node = loader.get_single_node()
        data = None if node is None else loader.construct_document(node)
    finally:
        loader.dispose()
    return node, data


def safe_load_with_node(stream: Any) -> Tuple[Any, Any]:
    """Return ``(root_node, data)`` for one YAML document.

    ``data`` is what ``yaml.safe_load(stream)`` returns. *stream* is a
    string or a seekable text file, read from its current position (0).

    Raises:
        yaml.YAMLError: As ``yaml.safe_load()`` raises it.
        UnicodeDecodeError: As ``yaml.safe_load()`` raises it for a file
            that is not valid in its encoding.
    """
    if FastSafeLoader is yaml.SafeLoader:
        return _load(yaml.SafeLoader, stream)

    is_file = hasattr(stream, "read")
    try:
        text = stream.read() if is_file else stream
        if isinstance(text, str) and not _NOT_PLAIN_ASCII.search(text):
            return _load(FastSafeLoader, text)
    except (yaml.YAMLError, UnicodeDecodeError):
        pass

    # Not plain ASCII, or libyaml rejected it: the pure-Python loader gives
    # the result and error it always gave. A file is loaded from the file,
    # so error marks still name it.
    if is_file:
        stream.seek(0)
    return _load(yaml.SafeLoader, stream)


def safe_load(stream: Any) -> Any:
    """Drop-in for ``yaml.safe_load()``; see :func:`safe_load_with_node`."""
    return safe_load_with_node(stream)[1]
