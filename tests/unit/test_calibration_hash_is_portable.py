# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""The calibration hash is recorded in a project file, so it must not depend on the OS."""

import hashlib

from ebuild.cli.commands import _hash_calibration


def expected_hash(entries):
    digest = hashlib.sha256()
    for name, content in entries:
        digest.update(f"{name}\0".encode("utf-8"))
        digest.update(hashlib.sha256(content).hexdigest().encode("utf-8"))
    return digest.hexdigest()


def test_mixed_case_names_hash_in_code_point_order(tmp_path):
    """"B" sorts before "a" on POSIX. Windows Path objects say otherwise."""
    for name in ("a.bin", "B.bin"):
        (tmp_path / name).write_bytes(name.encode())

    assert _hash_calibration(tmp_path) == expected_hash(
        [("B.bin", b"B.bin"), ("a.bin", b"a.bin")])


def test_nested_order_is_by_path_component(tmp_path):
    """Pins the order POSIX already used, so recorded hashes stay valid."""
    (tmp_path / "set").mkdir()
    (tmp_path / "set" / "x.bin").write_bytes(b"x")
    (tmp_path / "set.bin").write_bytes(b"s")

    assert _hash_calibration(tmp_path) == expected_hash(
        [("set/x.bin", b"x"), ("set.bin", b"s")])
