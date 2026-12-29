"""`ebuild repos link` given a file instead of a checkout directory.

click accepted any existing path, so a file reached DepsManager.link(),
whose FileNotFoundError("Path does not exist") escaped as a traceback that
also misdescribed a path that plainly exists.
"""
from pathlib import Path

from click.testing import CliRunner

from ebuild.cli.commands import cli


class _RecordingManager:
    links = []

    def link(self, name, path):
        self.links.append((name, path))


def test_link_to_a_file_is_a_usage_error(tmp_path: Path, monkeypatch) -> None:
    import ebuild.deps.manager as manager

    monkeypatch.setattr(manager, "DepsManager", _RecordingManager)
    _RecordingManager.links = []
    not_a_repo = tmp_path / "CMakeLists.txt"
    not_a_repo.write_text("", encoding="utf-8")

    result = CliRunner().invoke(cli, ["repos", "link", "eos", str(not_a_repo)])

    assert result.exit_code == 2, (result.output, result.exception)
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert "is a file" in result.output
    assert _RecordingManager.links == []


def test_link_to_a_directory_still_works(tmp_path: Path, monkeypatch) -> None:
    import ebuild.deps.manager as manager

    monkeypatch.setattr(manager, "DepsManager", _RecordingManager)
    _RecordingManager.links = []

    result = CliRunner().invoke(cli, ["repos", "link", "eos", str(tmp_path)])

    assert result.exit_code == 0, (result.output, result.exception)
    assert _RecordingManager.links == [("eos", str(tmp_path))]
