# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project
"""`ebuild integration` / `ebuild qemu` run from inside the ebuild checkout.

_find_workspace() treated any directory with an ``ebuild/`` child as the
workspace root. The ebuild checkout has one -- its own Python package -- so
run from there the checkout itself was taken as the workspace, the
"start IS a repo, go up one level" rule below it was never reached, and the
sibling eni/eai/eipc repos were not found.
"""
from ebuild.cli.integration import _find_workspace


def _workspace(tmp_path):
    ws = tmp_path / "EoS"
    for repo in ("eos", "eboot", "eni", "eai", "eipc"):
        (ws / repo).mkdir(parents=True)
    ebuild_repo = ws / "ebuild"
    (ebuild_repo / "ebuild" / "cli").mkdir(parents=True)
    (ebuild_repo / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (ws / "eos" / "build.yaml").write_text("project: {}\n", encoding="utf-8")
    return ws


def test_from_the_ebuild_checkout_the_workspace_is_its_parent(tmp_path):
    ws = _workspace(tmp_path)
    assert _find_workspace(ws / "ebuild") == ws


def test_from_a_sibling_repo_the_workspace_is_its_parent(tmp_path):
    ws = _workspace(tmp_path)
    assert _find_workspace(ws / "eos") == ws


def test_from_the_workspace_root_the_workspace_is_itself(tmp_path):
    ws = _workspace(tmp_path)
    assert _find_workspace(ws) == ws
