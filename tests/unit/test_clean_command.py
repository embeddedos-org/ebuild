# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``ebuild clean`` removes what a build left behind, or says why it cannot."""

import os
import stat

from click.testing import CliRunner

from ebuild.cli.commands import cli


def run_clean(tmp_path, monkeypatch, *args):
    monkeypatch.chdir(tmp_path)
    return CliRunner().invoke(cli, ["clean", *args])


def test_clean_removes_a_build_directory_with_read_only_files(tmp_path, monkeypatch):
    """Git objects are read-only, and Windows will not unlink those."""
    objects = tmp_path / "_build" / "_deps" / "lib" / ".git" / "objects"
    objects.mkdir(parents=True)
    packed = objects / "abc123"
    packed.write_bytes(b"blob")
    os.chmod(packed, stat.S_IREAD)

    result = run_clean(tmp_path, monkeypatch)

    assert result.exit_code == 0, (result.output, result.exception)
    assert not (tmp_path / "_build").exists()


def test_clean_reports_a_build_dir_that_is_a_file(tmp_path, monkeypatch):
    (tmp_path / "artifact").write_text("x", encoding="utf-8")

    result = run_clean(tmp_path, monkeypatch, "--build-dir", "artifact")

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Could not remove artifact" in result.output
    assert (tmp_path / "artifact").is_file()


def test_clean_without_a_build_directory_is_not_an_error(tmp_path, monkeypatch):
    result = run_clean(tmp_path, monkeypatch)
    assert result.exit_code == 0
    assert "Nothing to clean" in result.output
