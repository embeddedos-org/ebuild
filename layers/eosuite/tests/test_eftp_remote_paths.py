# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""
eFTP must pass a remote path to the remote shell as one word, so that a
name with a space or a shell character names that file and nothing else.
"""
import shlex
from types import SimpleNamespace

import pytest

import gui.apps.eftp as eftp_mod
from gui.apps.eftp import EFTP

HOST = "user@board"


class _Var:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def _remote_words(call_args):
    """The words the remote shell would run for one subprocess.run call."""
    cmd = call_args[0]
    local = cmd if isinstance(cmd, list) else shlex.split(cmd)
    after_host = local[local.index(HOST) + 1:]
    after_host = [w for w in after_host if w != "2>&1"]
    # ssh joins the remaining arguments with spaces for the remote shell
    return shlex.split(" ".join(after_host))


@pytest.fixture
def ftp(monkeypatch):
    calls = []

    def fake_run(*args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(eftp_mod.subprocess, "run", fake_run)
    f = EFTP.__new__(EFTP)
    f.remote_host = "board"
    f.remote_user = "user"
    f.remote_port = 22
    f.remote_path_var = _Var("/home/user/my files")
    f._log = lambda msg: None
    f._refresh_remote = lambda: None
    f.calls = calls
    return f


def test_delete_removes_only_the_selected_name(ftp, monkeypatch):
    monkeypatch.setattr(eftp_mod.messagebox, "askyesno", lambda *a, **k: True)
    ftp._get_selected_names = lambda tree: ["old backup; touch pwned"]
    ftp.remote_tree = None

    ftp._delete_selected()

    words = _remote_words(ftp.calls[0])
    assert words[0] == "rm"
    assert words[-1] == "/home/user/my files/old backup; touch pwned"
    assert "touch" not in words


def test_new_directory_is_one_path(ftp, monkeypatch):
    import tkinter.simpledialog
    monkeypatch.setattr(tkinter.simpledialog, "askstring",
                        lambda *a, **k: "new dir")

    ftp._mkdir_remote()

    words = _remote_words(ftp.calls[0])
    assert words[0] == "mkdir"
    assert words[-1] == "/home/user/my files/new dir"


def test_listing_is_of_one_path(monkeypatch):
    calls = []

    def fake_run(*args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(eftp_mod.subprocess, "run", fake_run)
    f = EFTP.__new__(EFTP)
    f.remote_host = "board"
    f.remote_user = "user"
    f.remote_port = 22
    f.remote_path_var = _Var("/home/user/my files")
    f._log = lambda msg: None
    f.remote_tree = SimpleNamespace(get_children=lambda: (),
                                    delete=lambda *a: None,
                                    insert=lambda *a, **k: None)
    f.conn_status = SimpleNamespace(config=lambda **k: None)
    f.status_var = _Var()

    f._refresh_remote()

    words = _remote_words(calls[0])
    assert words[0] == "ls"
    assert words[-1] == "/home/user/my files"
