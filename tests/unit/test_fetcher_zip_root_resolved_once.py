# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""A zip archive's members are checked against a root resolved once.

``_extract_zip`` resolved the extraction root, then called
``_path_is_within`` for every member, which resolved that root again. The
check now resolves it once per archive. These tests pin that what it accepts,
what it refuses and what it extracts are unchanged.
"""

import zipfile
from pathlib import Path

import pytest

from ebuild.packages.fetcher import FetchError, PackageFetcher


def _zip(path: Path, members):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members:
            zf.writestr(name, data)
    return path


def _extract(tmp_path, members):
    archive = _zip(tmp_path / "pkg.zip", members)
    dest = tmp_path / "out"
    PackageFetcher(tmp_path / "dl")._extract(archive, dest)
    return dest


def test_containment_is_decided_as_before(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    cases = [
        (root, True),
        (root / "a.c", True),
        (root / "src" / "deep" / "b.h", True),
        (root / ".." / "root" / "c.c", True),
        (root / ".." / "escape.c", False),
        (tmp_path / "root-evil" / "x", False),
        (tmp_path, False),
    ]
    resolved = root.resolve()
    for target, inside in cases:
        assert PackageFetcher._resolves_within(resolved, target) is inside, target
        assert PackageFetcher._path_is_within(root, target) is inside, target


def test_a_zip_extracts_every_member(tmp_path):
    members = [(f"pkg-1.0/src/f{i}.c", f"int f{i};\n") for i in range(50)]
    members.append(("pkg-1.0/README", "readme\n"))
    dest = _extract(tmp_path, members)

    for name, data in members:
        assert (dest / name).read_text() == data


@pytest.mark.parametrize("bad", ["../escape.c", "pkg/../../escape.c"])
def test_a_zip_member_outside_the_root_is_refused(tmp_path, bad):
    with pytest.raises(FetchError, match="Zip path traversal detected"):
        _extract(tmp_path, [("pkg/ok.c", "ok"), (bad, "evil")])
    assert not (tmp_path / "escape.c").exists()
    assert not (tmp_path / "out" / "pkg" / "ok.c").exists()


def test_a_sibling_with_the_root_as_prefix_is_refused(tmp_path):
    with pytest.raises(FetchError, match="Zip path traversal detected"):
        _extract(tmp_path, [("../out-evil/x.c", "evil")])
