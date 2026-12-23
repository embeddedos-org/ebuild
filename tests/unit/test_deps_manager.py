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


def test_git_current_branch_and_head_commit_run_rev_parse(tmp_path):
    with patch("ebuild.deps.manager.subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="develop\n", stderr=""
        )

        assert DepsManager._git_current_branch(tmp_path) == "develop"
        assert mock_run.call_args[0][0] == [
            "git", "-C", str(tmp_path), "rev-parse", "--abbrev-ref", "HEAD",
        ]

        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="abc1234\n", stderr=""
        )

        assert DepsManager._git_head_commit(tmp_path) == "abc1234"
        assert mock_run.call_args[0][0] == [
            "git", "-C", str(tmp_path), "rev-parse", "--short", "HEAD",
        ]


def test_git_current_branch_and_head_commit_fall_back_to_unknown(tmp_path):
    for error in (
        subprocess.CalledProcessError(128, "git"),
        FileNotFoundError("git"),
    ):
        with patch(
            "ebuild.deps.manager.subprocess.run", side_effect=error
        ):
            assert DepsManager._git_current_branch(tmp_path) == "(unknown)"
            assert DepsManager._git_head_commit(tmp_path) == "(unknown)"
