import subprocess
from unittest.mock import patch

from ebuild.deps.manager import DepsManager


def test_git_clone_without_branch_does_not_pass_branch(tmp_path):
    dest = tmp_path / "repo"

    with patch("ebuild.deps.manager.subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="", stderr=""
        )

        DepsManager._git_clone(
            "https://github.com/example/repo.git",
            dest,
            None,
            True,
        )

        command = mock_run.call_args[0][0]

        assert "--branch" not in command
        assert "master" not in command


def test_git_clone_with_branch_passes_branch(tmp_path):
    dest = tmp_path / "repo"

    with patch("ebuild.deps.manager.subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="", stderr=""
        )

        DepsManager._git_clone(
            "https://github.com/example/repo.git",
            dest,
            "develop",
            True,
        )

        command = mock_run.call_args[0][0]

        assert "--branch" in command
        assert "develop" in command


def test_default_config_branches_are_master():
    # Regression test for #81: DEFAULT_CONFIG once named "main" for eos and
    # eBoot, a branch neither repo has, so `ebuild setup` failed on every
    # first run. Every defaulted branch must be "master".
    from ebuild.deps import DEFAULT_CONFIG

    assert set(DEFAULT_CONFIG["repos"]) >= {"eos", "eboot"}
    for name, cfg in DEFAULT_CONFIG["repos"].items():
        assert cfg["branch"] == "master", f"{name}: {cfg['branch']!r}"


def _git(*args):
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def test_update_skips_a_clone_pinned_at_a_tag(tmp_path, monkeypatch):
    # Regression: `ebuild setup --eboot-branch v0.2.0` clones the tag, which
    # leaves a detached HEAD. `git pull --ff-only` refuses to run there, so
    # every `ebuild repos update` reported the intended pin as "failed".
    src = tmp_path / "src"
    src.mkdir()
    _git("-C", str(src), "init", "-q", "-b", "master")
    (src / "README").write_text("x\n", encoding="utf-8")
    _git("-C", str(src), "add", "README")
    _git("-C", str(src), "-c", "user.name=t", "-c", "user.email=t@t",
         "commit", "-q", "-m", "init")
    _git("-C", str(src), "tag", "v0.2.0")

    cache = tmp_path / "repos"
    _git("clone", "-q", "--branch", "v0.2.0", str(src), str(cache / "eboot"))
    _git("clone", "-q", "--branch", "master", str(src), str(cache / "eos"))
    monkeypatch.setenv("EBUILD_REPOS_DIR", str(cache))

    mgr = DepsManager.__new__(DepsManager)
    mgr._cli_overrides = {}
    mgr._config = {
        "repos": {
            "eos": {"branch": "master", "path": None},
            "eboot": {"branch": "v0.2.0", "path": None},
        },
    }

    results = mgr.update()

    assert results["eboot"] == "pinned at v0.2.0 (skipped)"
    # The control: a clone on a branch is still pulled.
    assert results["eos"] == "updated"
