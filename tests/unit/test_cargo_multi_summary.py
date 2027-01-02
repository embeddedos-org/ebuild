# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""`ebuild test` must read every summary `cargo test` prints, not the first.

cargo runs one binary per test target and prints a "running N tests" /
"test result:" block for each, ending with a "Doc-tests <crate>" block. For a
library crate without doc examples that last block is "running 0 tests". The
empty-run check matched that phrase anywhere in the output, so a crate whose
unit tests ran and passed was reported as:

    [error] cargo test completed without running a single test.
    exit=1
"""

import sys

import yaml
from click.testing import CliRunner

from ebuild.cli.commands import _parse_test_counts, cli


def _block(header, passed, failed, verdict="ok"):
    lines = [f"     {header}", "", f"running {passed + failed} tests"]
    lines += [f"test t{i} ... ok" for i in range(passed)]
    lines += [f"test f{i} ... FAILED" for i in range(failed)]
    lines += ["", f"test result: {verdict}. {passed} passed; {failed} failed; "
                  "0 ignored; 0 measured; 0 filtered out; finished in 0.00s", ""]
    return "\n".join(lines) + "\n"


UNIT_3_PASSED = _block("Running unittests src/lib.rs (target/debug/deps/demo-1a2b)", 3, 0)
INTEGRATION_2_PASSED = _block("Running tests/api.rs (target/debug/deps/api-3c4d)", 2, 0)
DOC_TESTS_EMPTY = _block("Doc-tests demo", 0, 0)
COMPILING = "   Compiling demo v0.1.0 (/work/demo)\n    Finished test target(s)\n"


class TestCargoCounts:
    def test_counts_are_summed_across_every_test_binary(self):
        out = COMPILING + UNIT_3_PASSED + INTEGRATION_2_PASSED + DOC_TESTS_EMPTY
        assert _parse_test_counts("cargo test", out) == (5, 0)

    def test_a_failing_block_contributes_to_the_summed_counts(self):
        out = COMPILING + UNIT_3_PASSED + _block(
            "Running tests/api.rs (target/debug/deps/api-3c4d)", 1, 2, "FAILED")
        assert _parse_test_counts("cargo test", out) == (4, 2)


class TestCargoVerdict:
    """Drives `ebuild test` with a stubbed runner that prints canned cargo
    output, as tests/unit/test_empty_test_run_is_not_a_pass.py does."""

    def _run(self, tmp_path, monkeypatch, output, exit_code=0):
        (tmp_path / "build.yaml").write_text(yaml.safe_dump({
            "project": {"name": "demo", "version": "1.0.0"},
            "workspace": {"backend": "ninja", "build_dir": "build"},
            "toolchain": {"target": "host"},
            "targets": [{"name": "demo", "type": "executable",
                         "sources": ["src/main.c"]}],
        }), encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        canned = tmp_path / "runner_stdout.txt"
        canned.write_text(output, encoding="utf-8")
        argv = [sys.executable, "-c",
                "import sys; sys.stdout.write("
                "open(sys.argv[1], encoding='utf-8').read()); "
                f"sys.exit({exit_code!r})",
                str(canned)]
        monkeypatch.setattr(
            "ebuild.cli.commands._resolve_test_runner",
            lambda *_a, **_kw: ("cargo test", argv, tmp_path))
        return CliRunner().invoke(cli, ["test"])

    def test_unit_tests_passing_with_empty_doc_tests_is_a_pass(self, tmp_path, monkeypatch):
        result = self._run(tmp_path, monkeypatch,
                           COMPILING + UNIT_3_PASSED + DOC_TESTS_EMPTY)
        assert "without running a single test" not in result.output
        assert result.exit_code == 0
        assert "All tests passed (3 passed, 0 failed)." in result.output

    def test_every_block_empty_is_still_no_tests(self, tmp_path, monkeypatch):
        result = self._run(
            tmp_path, monkeypatch,
            COMPILING + _block("Running unittests src/lib.rs "
                               "(target/debug/deps/demo-1a2b)", 0, 0)
            + DOC_TESTS_EMPTY)
        assert result.exit_code == 1
        assert "without running a single test" in result.output

    def test_a_failing_block_fails_the_command(self, tmp_path, monkeypatch):
        # cargo exits 101 when a test fails.
        result = self._run(
            tmp_path, monkeypatch,
            COMPILING + UNIT_3_PASSED + _block(
                "Running tests/api.rs (target/debug/deps/api-3c4d)", 1, 2, "FAILED"),
            exit_code=101)
        assert result.exit_code == 101
        assert "Tests failed (cargo test exited 101)." in result.output
        assert "All tests passed" not in result.output

    def test_tests_after_an_empty_first_block_are_counted(self, tmp_path, monkeypatch):
        # A crate with a binary target: src/main.rs runs no tests, the
        # library's unit and integration tests run after it.
        empty_bin = _block("Running unittests src/main.rs (target/debug/deps/demo-9f8e)", 0, 0)
        result = self._run(tmp_path, monkeypatch,
                           COMPILING + empty_bin + UNIT_3_PASSED
                           + INTEGRATION_2_PASSED + DOC_TESTS_EMPTY)
        assert result.exit_code == 0, result.output
        assert "All tests passed (5 passed, 0 failed)." in result.output


def test_ctest_counts_only_its_own_summary():
    # A test that runs ctest itself (a superbuild) has its nested summary
    # echoed under -V; ctest's own summary comes last.
    out = ("1/7 Test #1: superbuild ...\n"
           "100% tests passed, 0 tests failed out of 2\n"
           "...\n"
           "100% tests passed, 0 tests failed out of 7\n")
    assert _parse_test_counts("ctest", out) == (7, 0)
