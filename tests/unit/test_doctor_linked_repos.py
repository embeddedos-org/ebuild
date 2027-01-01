# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild doctor` must find the repos where the build finds them.

repo_checks() looked only at ~/.ebuild/repos/<name>. A repo linked with
`ebuild setup --eos-path` / `ebuild repos link`, named by EBUILD_EOS_PATH, or
cloned into a `cache_dir` set in ~/.ebuild/config.yaml was reported MISSING
with "run `ebuild setup`", and the doctor exited 1, although the build
resolves all of these (DepsManager.get_repo_path).
"""

import yaml

import ebuild.deps
from ebuild.system import doctor as doc
from ebuild.system.doctor import MISSING, OK, exit_code, repo_checks


def _isolate(monkeypatch, tmp_path, config=None):
    """Point ebuild's home at tmp_path, with an optional config.yaml."""
    home = tmp_path / "home"
    home.mkdir()
    config_path = home / "config.yaml"
    if config is not None:
        config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.setattr(ebuild.deps, "EBUILD_CONFIG_PATH", config_path)
    monkeypatch.setattr(ebuild.deps, "EBUILD_REPOS_DIR", home / "repos")
    for var in ("EBUILD_REPOS_DIR", "EBUILD_EOS_PATH", "EBUILD_EBOOT_PATH"):
        monkeypatch.delenv(var, raising=False)
    return home


def _checkout(path):
    (path / ".git").mkdir(parents=True)
    return path


def _by_name(checks):
    return {c.name: c for c in checks}


def test_repos_linked_in_the_config_are_found(monkeypatch, tmp_path):
    eos = _checkout(tmp_path / "work" / "eos")
    eboot = tmp_path / "work" / "eBoot"   # a linked tree need not be a clone
    eboot.mkdir()
    _isolate(monkeypatch, tmp_path, {"repos": {
        "eos": {"path": str(eos)}, "eboot": {"path": str(eboot)}}})

    checks = _by_name(repo_checks())

    assert checks["eos repo"].status == OK
    assert str(eos.resolve()) in checks["eos repo"].detail
    assert checks["eboot repo"].status == OK
    assert exit_code(list(checks.values())) == 0


def test_a_repo_named_by_the_environment_is_found(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    eos = _checkout(tmp_path / "eos-src")
    monkeypatch.setenv("EBUILD_EOS_PATH", str(eos))

    checks = _by_name(repo_checks())

    assert checks["eos repo"].status == OK
    assert checks["eboot repo"].status == MISSING


def test_a_configured_cache_dir_is_where_clones_are_looked_for(monkeypatch, tmp_path):
    cache = tmp_path / "shared-cache"
    _checkout(cache / "eos")
    _checkout(cache / "eboot")
    _isolate(monkeypatch, tmp_path, {"cache_dir": str(cache)})

    assert all(c.status == OK for c in repo_checks())


def test_the_cache_dir_environment_variable_wins(monkeypatch, tmp_path):
    cache = tmp_path / "env-cache"
    _checkout(cache / "eos")
    _checkout(cache / "eboot")
    _isolate(monkeypatch, tmp_path, {"cache_dir": str(tmp_path / "unused")})
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(cache))

    assert all(c.status == OK for c in repo_checks())


def test_a_link_that_no_longer_exists_falls_back_to_the_cache(monkeypatch, tmp_path):
    home = _isolate(monkeypatch, tmp_path, {"repos": {
        "eos": {"path": str(tmp_path / "gone")}}})

    checks = _by_name(repo_checks())

    assert checks["eos repo"].status == MISSING
    assert str(home / "repos" / "eos") in checks["eos repo"].detail


def test_reading_the_config_creates_nothing(monkeypatch, tmp_path):
    home = _isolate(monkeypatch, tmp_path)

    repo_checks()

    assert list(home.iterdir()) == []
    assert doc.exit_code(repo_checks()) == 1
