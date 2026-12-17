# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""compare() in scripts/check_vendor_drift.py walks each tree once.

It must report exactly what the rglob-and-stat version reported: the same
drifted paths in the same order, and the same one-side-only counts, with
anything under a ``.git`` directory ignored on both sides.
"""

import filecmp
import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "check_vendor_drift", REPO_ROOT / "scripts" / "check_vendor_drift.py"
)
check_vendor_drift = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_vendor_drift)


def _reference_compare(local_root: Path, upstream_root: Path):
    """The rglob-based compare() this script used before the single walk."""
    drifted = []
    only_here = 0
    for local_file in sorted(local_root.rglob("*")):
        if not local_file.is_file() or ".git" in local_file.parts:
            continue
        rel = local_file.relative_to(local_root).as_posix()
        upstream_file = upstream_root / rel
        if not upstream_file.is_file():
            only_here += 1
        elif not filecmp.cmp(local_file, upstream_file, shallow=False):
            drifted.append(rel)
    only_upstream = 0
    for upstream_file in upstream_root.rglob("*"):
        if not upstream_file.is_file() or ".git" in upstream_file.parts:
            continue
        rel = upstream_file.relative_to(upstream_root).as_posix()
        if not (local_root / rel).is_file():
            only_upstream += 1
    return drifted, only_here, only_upstream


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_compare_matches_rglob_reference(tmp_path: Path) -> None:
    local = tmp_path / "local"
    upstream = tmp_path / "upstream"
    same = ["a.c", "src/b.c", "src/deep/c.h", "a-b/x.c", "a/b.c", "A/z.c"]
    for rel in same:
        _write(local, rel, rel)
        _write(upstream, rel, rel)
    for rel in ("src/drift.c", "a/drift.c", "a-b/drift.c", "zz/last.c"):
        _write(local, rel, "local\n")
        _write(upstream, rel, "upstream\n")
    _write(local, "only/here.c", "x")
    _write(local, "src/only_here.c", "x")
    _write(upstream, "only/upstream.c", "x")
    _write(upstream, "docs/new.md", "x")
    # Repository metadata is never compared, on either side.
    _write(upstream, ".git/HEAD", "ref: refs/heads/master\n")
    _write(upstream, ".git/objects/ab/cdef", "blob")
    _write(local, "sub/.git/config", "[core]\n")
    _write(local, "mod/.git", "gitdir: ../.git/modules/mod\n")
    (upstream / "empty_dir").mkdir()

    expected = _reference_compare(local, upstream)
    filecmp.clear_cache()
    actual = check_vendor_drift.compare(local, upstream)

    assert actual == expected
    assert actual[0] == ["a/drift.c", "a-b/drift.c", "src/drift.c", "zz/last.c"]
    assert actual[1:] == (2, 2)


def test_compare_of_identical_trees_reports_nothing(tmp_path: Path) -> None:
    for side in ("local", "upstream"):
        for i in range(30):
            _write(tmp_path / side, f"d{i % 4}/f{i}.c", str(i))
    assert check_vendor_drift.compare(tmp_path / "local", tmp_path / "upstream") == ([], 0, 0)
