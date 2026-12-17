# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Content hashing shared across ebuild packages.

Kept as a stdlib-only leaf module so ``cli``, ``packages`` and
``validation`` can share one file digest without importing each other.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK_SIZE = 1 << 20


def sha256_file(path: Path) -> str:
    """Return the hex SHA-256 of a file's contents.

    hashlib.file_digest() (Python 3.11+) reads into one reused 256 KiB
    buffer. Reading 1 MiB chunks allocated a fresh 1 MiB buffer per read,
    even for a small file, so file_digest() is faster, most of all on small
    files, and needs about an eighth of the peak memory. Older Pythons keep
    the chunked read; the digest is the same either way.
    """
    with open(path, "rb") as fh:
        file_digest = getattr(hashlib, "file_digest", None)
        if file_digest is not None:
            return file_digest(fh, "sha256").hexdigest()
        digest = hashlib.sha256()
        for chunk in iter(lambda: fh.read(_CHUNK_SIZE), b""):
            digest.update(chunk)
        return digest.hexdigest()
