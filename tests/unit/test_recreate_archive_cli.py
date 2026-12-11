# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Argument handling and exit codes of ebuild.build.recreate_archive.

The archiver-missing paths are covered in test_ninja_backend.py. These cover
the remaining contract: a short argument list is a usage error, the old
archive is removed before the archiver runs, the archiver's exit code is
passed through, and an archive that cannot be removed stops the run.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from ebuild.build import recreate_archive
from ebuild.build.recreate_archive import main


@pytest.mark.parametrize("argv", [[], ["out.a"], ["out.a", "ar", "rcs"]])
def test_too_few_arguments_is_a_usage_error(argv, capsys):
    assert main(argv) == 2
    assert "expected $out $ar rcs $out" in capsys.readouterr().err


def test_stale_archive_is_removed_before_archiver_runs(tmp_path):
    archive = tmp_path / "libx.a"
    archive.write_bytes(b"stale members")
    seen = tmp_path / "seen.txt"
    # The "archiver" is the Python interpreter: it records whether the old
    # archive was still present when it ran, then writes a fresh one.
    script = (
        "import os, sys; "
        f"open({str(seen)!r}, 'w').write(str(os.path.exists({str(archive)!r}))); "
        f"open({str(archive)!r}, 'wb').write(b'fresh')"
    )

    rc = main([str(archive), sys.executable, "-c", script])

    assert rc == 0
    assert seen.read_text() == "False"
    assert archive.read_bytes() == b"fresh"


def test_missing_archive_is_not_an_error(tmp_path):
    archive = tmp_path / "never-built.a"

    assert main([str(archive), sys.executable, "-c", "pass"]) == 0


@pytest.mark.parametrize("code", [1, 3])
def test_archiver_exit_code_is_returned(tmp_path, code):
    rc = main([str(tmp_path / "x.a"), sys.executable, "-c", f"raise SystemExit({code})"])

    assert rc == code


def test_archive_that_cannot_be_removed_stops_before_archiving(tmp_path, capsys):
    blocker = tmp_path / "libx.a"
    blocker.mkdir()  # unlink() on a directory raises OSError on every platform
    marker = tmp_path / "ran"

    rc = main([str(blocker), sys.executable, "-c", f"open({str(marker)!r}, 'w')"])

    assert rc == 1
    assert "cannot remove archive" in capsys.readouterr().err
    assert not marker.exists()
    assert blocker.is_dir()


def test_archiver_that_fails_to_launch_is_reported(tmp_path, monkeypatch, capsys):
    def no_exec(cmd):
        raise OSError("exec format error")

    monkeypatch.setattr(recreate_archive.subprocess, "call", no_exec)

    out = str(tmp_path / "x.a")
    rc = main([out, sys.executable, "rcs", out])

    assert rc == 1
    assert "exec format error" in capsys.readouterr().err


def test_script_entry_point_runs_when_invoked_by_path(tmp_path):
    """Ninja runs the helper as a script, not via ``-m``."""
    script = Path(recreate_archive.__file__)

    result = subprocess.run(
        [sys.executable, str(script), "only-one-arg"], capture_output=True, text=True
    )

    assert result.returncode == 2
    assert "expected" in result.stderr
