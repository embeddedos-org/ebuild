# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Unit tests for ebuild.build.ninja_backend.NinjaBackend."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

from ebuild.build import layout
from ebuild.build.ninja_backend import NinjaBackend, escape_ninja_path
from ebuild.build.toolchain import ResolvedToolchain
from ebuild.core.config import ConfigError, ProjectConfig, TargetConfig


def _toolchain():
    return SimpleNamespace(cc="cc", cxx="c++", ar="ar")


def test_executable_path_is_reexported_for_backend_compatibility():
    """Existing Ninja imports must resolve to the neutral layout helper."""
    from ebuild.build.ninja_backend import executable_output_path as legacy_path

    assert legacy_path is layout.executable_output_path


class TestNinjaBackendSharedLibrary(unittest.TestCase):
    """A shared_library target must link with the platform's shared-object
    flag and get the same -L/-l wiring as executables. Previously it used the
    link_shared rule but emitted no ldflags and no libs line at all, so any
    -L/-l from `uses` and any target ldflags were silently dropped."""

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)

    def _generate(self, name: str, target: TargetConfig, package_paths=None) -> str:
        build_dir = Path(self._tmpdir.name) / name
        config = ProjectConfig(name="proj", version="1.0", targets=[target], source_dir=build_dir)
        backend = NinjaBackend(config, build_dir, _toolchain(), package_paths=package_paths)
        backend.generate()
        return (build_dir / "build.ninja").read_text(encoding="utf-8")

    def test_shared_library_gets_shared_flag(self):
        target = TargetConfig(name="mylib", target_type="shared_library", sources=["lib.c"])
        ninja = self._generate("shared", target)

        shared_flag = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        self.assertIn(shared_flag, ninja)
        # It must go through a compiler-driver rule, not the `ar` archiver.
        # link_shared is that rule, and it carries the shared-object flag so
        # the flag is never repeated in the edge's ldflags.
        lib_line = next(line for line in ninja.splitlines() if "libmylib" in line and line.startswith("build"))
        self.assertIn(": link_shared ", lib_line)
        self.assertNotIn(": ar_rule", lib_line)

    def test_shared_library_gets_lib_dirs_and_libs(self):
        target = TargetConfig(
            name="mylib", target_type="shared_library", sources=["lib.c"], uses=["zlib"]
        )
        lib_dir = Path(self._tmpdir.name) / "zlib-lib"
        package_paths = {
            "zlib": SimpleNamespace(include_dirs=[], lib_dirs=[lib_dir], libraries=["z"])
        }
        ninja = self._generate("shared_libs", target, package_paths=package_paths)

        self.assertIn(f"-L{lib_dir}", ninja)
        self.assertIn("libs = -lz", ninja)

    def test_static_library_unaffected(self):
        target = TargetConfig(name="mylib", target_type="static_library", sources=["lib.c"])
        ninja = self._generate("static", target)

        self.assertIn(": ar_rule", ninja)

        # The link_shared *rule* is always declared in the preamble, so the
        # bare string "-shared" is present in every generated file. What must
        # be absent is any build *edge* that uses it.
        edges = [line for line in ninja.splitlines() if line.startswith("build ")]
        self.assertTrue(edges, "no build edges were generated")
        for edge in edges:
            self.assertNotIn(": link_shared ", edge)
            self.assertNotIn(": link ", edge)


class TestNinjaPathEscapingContract(unittest.TestCase):
    """Ninja splits build statements on unescaped spaces and colons.

    Renamed from TestNinjaPathEscaping: a second class of that name is
    defined further down this file, and the later definition replaced this
    one, so none of these four ever ran.

    A Windows absolute path puts a drive-letter colon into the output field, so
    Ninja read the statement as a rule separator and rejected every generated
    file with "expected build command name" -- the backend produced no usable
    build on Windows at all. Paths in build statements must be escaped;
    variable values must not be, or the flags reach the compiler mangled.
    """

    def test_colons_and_spaces_in_paths_are_escaped(self):
        self.assertEqual(escape_ninja_path(r"C:\build\main.o"), r"C$:\build\main.o")
        self.assertEqual(escape_ninja_path("/tmp/my project/main.o"), "/tmp/my$ project/main.o")

    def test_dollar_is_escaped_before_the_escapes_it_introduces(self):
        self.assertEqual(escape_ninja_path("a$b"), "a$$b")
        self.assertEqual(escape_ninja_path("a$b:c"), "a$$b$:c")

    def test_ordinary_posix_paths_are_unchanged(self):
        self.assertEqual(escape_ninja_path("/tmp/build/obj/app/src/main.o"),
                         "/tmp/build/obj/app/src/main.o")

    def test_every_build_statement_has_one_unescaped_colon(self):
        with tempfile.TemporaryDirectory() as tmp:
            build_dir = Path(tmp) / "b"
            target = TargetConfig(name="app", target_type="executable",
                                  sources=["main.c"])
            config = ProjectConfig(name="proj", version="1.0", targets=[target],
                                   source_dir=build_dir)
            NinjaBackend(config, build_dir, _toolchain()).generate()
            ninja = (build_dir / "build.ninja").read_text(encoding="utf-8")

            for line in ninja.splitlines():
                if not line.startswith("build "):
                    continue
                # The only unescaped colon is the one separating outputs from
                # the rule name.
                stripped = line.replace("$:", "").replace("$$", "")
                self.assertEqual(stripped.count(":"), 1, line)


@pytest.mark.ebuild
class TestObjectPathNamespacing:
    """Object files are namespaced by target: ``obj/<target>/<source>.o``.

    Two targets may legitimately list the same source -- a library and a test
    binary sharing a helper, or one source built twice with different defines.
    Naming an object from the source alone makes both targets claim one
    output, which ninja rejects with "multiple rules generate ...", and
    silently drops one target's cflags before it ever gets there.
    """

    @staticmethod
    def _shared_source_config(tmp_path, app_sources):
        return ProjectConfig(
            name="shared_source",
            version="1.0.0",
            targets=[
                TargetConfig(
                    name="util",
                    target_type="static_library",
                    sources=["src/util.c"],
                    defines=["BUILD_LIB=1"],
                ),
                TargetConfig(
                    name="app",
                    target_type="executable",
                    sources=app_sources,
                    defines=["BUILD_APP=1"],
                ),
            ],
            source_dir=tmp_path,
        )

    def test_shared_source_gets_one_object_per_target(self, tmp_path):
        """A source used by two targets must compile to two distinct objects."""
        config = self._shared_source_config(tmp_path, ["src/main.c", "src/util.c"])

        build_dir = tmp_path / "_build"
        NinjaBackend(config, build_dir, ResolvedToolchain()).generate()

        ninja_content = (build_dir / "build.ninja").read_text(encoding="utf-8")

        # Split on the rule separator rather than the first colon: on Windows
        # the object path starts with a drive letter.
        outputs = [
            line[len("build "):].split(": cc ", 1)[0].strip()
            for line in ninja_content.splitlines()
            if line.startswith("build ") and ": cc " in line
        ]
        assert len(outputs) == 3, f"expected 3 compile edges, got {outputs}"
        assert len(set(outputs)) == 3, f"duplicate object outputs: {outputs}"

        # Each target's defines must survive onto its own object.
        assert "-DBUILD_LIB=1" in ninja_content
        assert "-DBUILD_APP=1" in ninja_content

    @pytest.mark.parametrize("app_sources", [
        ["src/main.c", "src/util.c"],
        ["src/util.c", "src/util.S"],
    ])
    def test_shared_source_manifest_is_valid_ninja(self, tmp_path, monkeypatch, app_sources):
        """The generated manifest must load in real ninja, not just look right.

        Ninja treats two edges producing one output as an error, so this is
        the check that actually proves the generated build is usable.

        The build directory is relative and the working directory is the
        project root, mirroring how ``ebuild build`` invokes the backend.
        """
        pytest.importorskip("ninja", reason="ninja package not installed")

        src_dir = tmp_path / "src"
        src_dir.mkdir()
        (src_dir / "util.c").write_text(
            "int util_answer(void) { return 42; }\n", encoding="utf-8"
        )
        (src_dir / "main.c").write_text(
            "int util_answer(void);\n"
            "int main(void) { return util_answer() == 42 ? 0 : 1; }\n",
            encoding="utf-8",
        )
        (src_dir / "util.S").write_text("", encoding="utf-8")

        config = self._shared_source_config(tmp_path, app_sources)

        monkeypatch.chdir(tmp_path)
        build_dir = Path("_build")
        NinjaBackend(config, build_dir, ResolvedToolchain()).generate()

        # -n parses and validates the manifest without running the compiler,
        # so this test needs no toolchain on the machine running it.
        result = subprocess.run(
            [sys.executable, "-m", "ninja", "-f", str(build_dir / "build.ninja"), "-n"],
            cwd=str(tmp_path),
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            "ninja rejected the generated manifest:\n"
            f"{result.stdout}\n{result.stderr}"
        )

    @pytest.mark.parametrize("sources", [["src/main.c"], ["src/start.c", "src/start.S"]])
    def test_object_outputs_preserve_source_extensions(self, tmp_path, sources):
        """Distinct source filenames must stay distinct in both generated files."""
        config = ProjectConfig(
            name="source_extensions", version="1.0", source_dir=tmp_path,
            targets=[TargetConfig(name="app", target_type="executable", sources=sources)],
        )
        build_dir = tmp_path / "_build"
        NinjaBackend(config, build_dir, ResolvedToolchain()).generate()

        manifest = (build_dir / "build.ninja").read_text(encoding="utf-8")
        compile_edges = [line for line in manifest.splitlines() if ": cc " in line]
        objects = [build_dir / "obj" / "app" / (src + ".o") for src in sources]
        assert compile_edges == [
            f"build {escape_ninja_path(obj)}: cc {escape_ninja_path(src)}"
            for src, obj in zip(sources, objects)
        ]
        link_edge = next(line for line in manifest.splitlines() if ": link " in line)
        assert link_edge.split(": link ", 1)[1] == " ".join(
            escape_ninja_path(obj) for obj in objects
        )

        commands = json.loads((build_dir / "compile_commands.json").read_text(encoding="utf-8"))
        assert [entry["file"] for entry in commands] == sources
        assert [entry["command"].split(" -o ", 1)[1] for entry in commands] == [
            str(obj) for obj in objects
        ]

    def test_compile_commands_distinguishes_shared_source_entries(self, tmp_path):
        """compile_commands.json entries for a shared source must differ.

        Two targets compiling one file legitimately produce two entries; each
        needs its own -o so a consumer can tell them apart.
        """
        config = self._shared_source_config(tmp_path, ["src/util.c"])

        build_dir = tmp_path / "_build"
        NinjaBackend(config, build_dir, ResolvedToolchain()).generate()

        cc_data = json.loads(
            (build_dir / "compile_commands.json").read_text(encoding="utf-8")
        )
        shared = [e for e in cc_data if e["file"] == "src/util.c"]
        assert len(shared) == 2
        assert shared[0]["command"] != shared[1]["command"]

        # Differing commands alone are not enough -- the per-target defines
        # would differ regardless. It is the object each entry names that has
        # to be distinct, which is what a consumer keys on.
        objects = [e["command"].split(" -o ", 1)[1].strip() for e in shared]
        assert len(set(objects)) == 2, f"entries name the same object: {objects}"


class TestInternalLibraryLinking:
    """An executable links the archive of each static library it depends on.

    The lookup from a `depends` name to a static_library target is built once
    per manifest rather than rescanning every target per dependency; these
    pin the output that lookup must keep producing.
    """

    @staticmethod
    def _link_inputs(build_dir, app_name):
        lines = (build_dir / "build.ninja").read_text(encoding="utf-8").splitlines()
        out = escape_ninja_path(layout.executable_output_path(build_dir, app_name))
        [line] = [l for l in lines if l.startswith(f"build {out}: link ")]
        return line.split(": link ", 1)[1].split(" ")

    def test_static_dependencies_are_linked_in_depends_order(self, tmp_path):
        config = ProjectConfig(
            name="linking",
            version="1.0.0",
            targets=[
                TargetConfig(name="app", target_type="executable",
                             sources=["main.c"],
                             depends=["beta", "shared", "alpha", "absent"]),
                TargetConfig(name="alpha", target_type="static_library",
                             sources=["a.c"]),
                TargetConfig(name="beta", target_type="static_library",
                             sources=["b.c"]),
                TargetConfig(name="shared", target_type="shared_library",
                             sources=["s.c"]),
            ],
            source_dir=tmp_path,
        )
        build_dir = tmp_path / "_build"
        NinjaBackend(config, build_dir, _toolchain()).generate()

        inputs = self._link_inputs(build_dir, "app")
        archives = [i for i in inputs if not i.endswith(".o")]
        # Only static libraries become link inputs; a shared library or an
        # unknown name contributes no archive.
        assert archives == [
            escape_ninja_path(build_dir / "libbeta.a"),
            escape_ninja_path(build_dir / "libalpha.a"),
        ]

    def test_each_same_named_static_library_contributes_an_archive(self, tmp_path):
        """Pins existing output: one archive input per matching static_library.

        Duplicate target names are not a working configuration, but the
        manifest for one must not change because the lookup became a map.
        """
        config = ProjectConfig(
            name="dupes",
            version="1.0.0",
            targets=[
                TargetConfig(name="app", target_type="executable",
                             sources=["main.c"], depends=["a"]),
                TargetConfig(name="a", target_type="static_library",
                             sources=["a1.c"]),
                TargetConfig(name="a", target_type="static_library",
                             sources=["a2.c"]),
            ],
            source_dir=tmp_path,
        )
        build_dir = tmp_path / "_build"
        NinjaBackend(config, build_dir, _toolchain()).generate()

        archives = [i for i in self._link_inputs(build_dir, "app") if not i.endswith(".o")]
        assert archives == [escape_ninja_path(build_dir / "liba.a")] * 2

    def test_every_object_edge_carries_the_target_cflags(self, tmp_path):
        config = ProjectConfig(
            name="cflags",
            version="1.0.0",
            targets=[
                TargetConfig(name="app", target_type="executable",
                             sources=["one.c", "two.c", "three.c"],
                             defines=["MODE=2"]),
                TargetConfig(name="bare", target_type="static_library",
                             sources=["x.c", "y.c"]),
            ],
            source_dir=tmp_path,
        )
        build_dir = tmp_path / "_build"
        NinjaBackend(config, build_dir, _toolchain()).generate()

        lines = (build_dir / "build.ninja").read_text(encoding="utf-8").splitlines()
        cc_edges = [i for i, l in enumerate(lines) if l.startswith("build ") and ": cc " in l]
        assert len(cc_edges) == 5
        for i in cc_edges:
            # Ninja paths use backslashes on Windows; normalise before matching.
            if "/app/" in lines[i].replace("\\", "/"):
                assert lines[i + 1] == "  cflags = -DMODE=2"
            else:
                # A target with no flags gets no cflags line at all.
                assert lines[i + 1] == ""


@pytest.mark.ebuild
class TestNinjaPathEscaping:
    """Paths in build statements must be escaped for Ninja's lexer.

    Ninja ends the output list at the first unescaped ``:`` and splits on
    unescaped spaces. Neither is an error -- a Windows drive letter or a
    directory with a space parses into several wrong targets instead of one
    right one, so the manifest either fails to build the requested target or
    fails much later with a confusing message.
    """

    def test_escapes_space_colon_and_dollar(self):
        assert escape_ninja_path("a b") == "a$ b"
        assert escape_ninja_path("C:/x") == "C$:/x"
        assert escape_ninja_path("a$b") == "a$$b"

    def test_dollar_is_escaped_before_the_others(self):
        """Order matters. Escaping the space first would leave a ``$`` that
        the dollar pass then doubles, yielding ``$$ `` -- a literal dollar
        followed by a separator rather than an escaped space."""
        assert escape_ninja_path("a b:c") == "a$ b$:c"

    def test_leaves_ordinary_paths_untouched(self):
        assert escape_ninja_path("src/main.c") == "src/main.c"

    @staticmethod
    def _config_in(build_dir, source_dir):
        return ProjectConfig(
            name="spacey",
            version="1.0.0",
            targets=[
                TargetConfig(
                    name="app",
                    target_type="executable",
                    sources=["main.c"],
                )
            ],
            source_dir=source_dir,
        )

    def test_build_dir_with_a_space_is_escaped_in_the_manifest(self, tmp_path):
        build_dir = tmp_path / "dir with space" / "_build"
        NinjaBackend(
            self._config_in(build_dir, tmp_path), build_dir, ResolvedToolchain()
        ).generate()

        manifest = (build_dir / "build.ninja").read_text(encoding="utf-8")
        build_lines = [ln for ln in manifest.splitlines() if ln.startswith("build ")]
        assert build_lines

        for line in build_lines:
            # The path is escaped, so no raw space survives before the rule
            # separator, and the drive colon does not terminate the outputs.
            outputs = line[len("build "):].split(": ", 1)[0]
            assert " " not in outputs.replace("$ ", ""), line
            assert "$ " in outputs, line

    def test_ninja_parses_a_spacey_path_as_one_target(self, tmp_path):
        """The check that matters: real ninja must resolve one target, not four.

        A string assertion cannot catch this -- an unescaped path parses
        cleanly and is simply wrong.
        """
        pytest.importorskip("ninja", reason="ninja package not installed")

        source_dir = tmp_path / "dir with space"
        source_dir.mkdir()
        (source_dir / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")

        build_dir = source_dir / "_build"
        NinjaBackend(
            self._config_in(build_dir, source_dir), build_dir, ResolvedToolchain()
        ).generate()

        result = subprocess.run(
            [
                sys.executable, "-m", "ninja",
                "-f", str(build_dir / "build.ninja"),
                "-t", "targets", "all",
            ],
            cwd=str(source_dir),
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f"ninja rejected the manifest:\n{result.stdout}\n{result.stderr}"
        )

        # One compile edge and one link edge -- not one per path fragment.
        targets = [ln for ln in result.stdout.strip().splitlines() if ln.strip()]
        assert len(targets) == 2, f"expected 2 targets, got {targets}"
        assert all("dir with space" in t for t in targets), targets

    def test_escaping_does_not_leak_into_compile_commands(self, tmp_path):
        """compile_commands.json is JSON consumed by clang tooling, not a
        Ninja manifest. A ``$:`` or ``$ `` there would be a corrupt path."""
        source_dir = tmp_path / "dir with space"
        source_dir.mkdir()
        build_dir = source_dir / "_build"
        NinjaBackend(
            self._config_in(build_dir, source_dir), build_dir, ResolvedToolchain()
        ).generate()

        cc_data = json.loads(
            (build_dir / "compile_commands.json").read_text(encoding="utf-8")
        )
        assert cc_data
        for entry in cc_data:
            assert "$:" not in entry["command"]
            assert "$ " not in entry["command"]


def _stub_tool(tmp_path, name: str, script_body: str) -> Path:
    """A host tool stand-in driven by sys.executable.

    Same pattern as ``tests/unit/test_package_efw.py``: Windows cannot run a
    ``#!/bin/sh`` script, so the launcher is a ``.bat`` there and a shell
    wrapper elsewhere.
    """
    import os
    import stat

    script = tmp_path / f"_{name}_impl.py"
    script.write_text(script_body, encoding="utf-8")
    if os.name == "nt":
        tool = tmp_path / f"{name}.bat"
        tool.write_text(
            f'@echo off\r\n"{sys.executable}" "{script}" %*\r\n', encoding="utf-8"
        )
    else:
        tool = tmp_path / name
        tool.write_text(
            f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8"
        )
        tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    return tool


def _stub_cc(tmp_path) -> Path:
    """Compile by writing the object and a trivial depfile — no real compiler."""
    return _stub_tool(
        tmp_path,
        "cc",
        "\n".join(
            [
                "import pathlib, sys",
                "argv = sys.argv[1:]",
                "out = dep = src = None",
                "i = 0",
                "while i < len(argv):",
                "    if argv[i] == '-o' and i + 1 < len(argv):",
                "        out = argv[i + 1]; i += 2",
                "    elif argv[i] == '-MF' and i + 1 < len(argv):",
                "        dep = argv[i + 1]; i += 2",
                "    elif argv[i] == '-c' and i + 1 < len(argv):",
                "        src = argv[i + 1]; i += 2",
                "    else:",
                "        i += 1",
                "path = pathlib.Path(out)",
                "path.parent.mkdir(parents=True, exist_ok=True)",
                "path.write_bytes(b'obj:' + pathlib.Path(src).name.encode())",
                "if dep:",
                "    pathlib.Path(dep).write_text(f'{out}: {src}\\n', encoding='utf-8')",
                "",
            ]
        ),
    )


def _stub_ar(tmp_path) -> Path:
    """Archiver with real ``ar r`` update semantics: omitted members stay.

    That is the defect under test. If the Ninja rule only runs ``ar rcs``
    against an existing archive, removed objects survive. Recreating the
    archive first makes this stub retain only the current inputs.
    """
    return _stub_tool(
        tmp_path,
        "ar",
        "\n".join(
            [
                "import pathlib, sys",
                "op = sys.argv[1]",
                "archive = pathlib.Path(sys.argv[2])",
                "members = sys.argv[3:]",
                "if op == 't':",
                "    sys.stdout.write(archive.read_text(encoding='utf-8') if archive.exists() else '')",
                "    raise SystemExit(0)",
                "if 'r' not in op:",
                "    raise SystemExit(f'unsupported ar op: {op}')",
                "names = {}",
                "if archive.exists():",
                "    for line in archive.read_text(encoding='utf-8').splitlines():",
                "        if line:",
                "            names[pathlib.Path(line).name] = pathlib.Path(line).name",
                "for member in members:",
                "    names[pathlib.Path(member).name] = pathlib.Path(member).name",
                "archive.parent.mkdir(parents=True, exist_ok=True)",
                "archive.write_text(('\\n'.join(names.values()) + '\\n') if names else '', encoding='utf-8')",
                "",
            ]
        ),
    )


@pytest.mark.ebuild
class TestStaticArchiveRecreation:
    """Removing a static-library source must drop its object from the archive."""

    def test_ar_rule_invokes_helper_by_path(self, tmp_path):
        """The generated rule must delete-then-archive via the helper script."""
        target = TargetConfig(
            name="helpers", target_type="static_library", sources=["keep.c"]
        )
        config = ProjectConfig(
            name="proj", version="1.0", targets=[target], source_dir=tmp_path
        )
        build_dir = tmp_path / "build"
        NinjaBackend(config, build_dir, _toolchain()).generate()
        ninja = (build_dir / "build.ninja").read_text(encoding="utf-8")

        ar_rule = ninja.split("rule ar_rule\n", 1)[1].split("\nrule ", 1)[0]
        assert "recreate_archive.py" in ar_rule
        assert "-m ebuild.build.recreate_archive" not in ar_rule
        assert ar_rule.strip().startswith("command =")
        # The bare update form is exactly the bug; it must not be the rule body.
        assert "command = $ar rcs $out $in" not in ninja

    def test_removing_source_drops_archive_member_with_stub_tools(self, tmp_path):
        """Incremental rebuild must not keep a removed object in the archive.

        Uses Python stub ``cc``/``ar`` tools so this runs without a host
        toolchain (including on Windows CI runners that have no gcc).
        """
        pytest.importorskip("ninja", reason="ninja package not installed")

        source_dir = tmp_path / "project"
        source_dir.mkdir()
        (source_dir / "keep.c").write_text("int keep(void) { return 1; }\n", encoding="utf-8")
        (source_dir / "removed.c").write_text(
            "int removed(void) { return 42; }\n", encoding="utf-8"
        )

        cc = _stub_cc(tmp_path)
        ar = _stub_ar(tmp_path)
        library = TargetConfig(
            name="helpers",
            target_type="static_library",
            sources=["keep.c", "removed.c"],
        )
        config = ProjectConfig(
            name="archive-regression",
            version="1.0",
            source_dir=source_dir,
            targets=[library],
        )
        build_dir = source_dir / "build"
        archive = build_dir / "libhelpers.a"
        toolchain = SimpleNamespace(cc=str(cc), cxx=str(cc), ar=str(ar))

        def build():
            NinjaBackend(config, build_dir, toolchain).generate()
            result = subprocess.run(
                [sys.executable, "-m", "ninja", "-f", str(build_dir / "build.ninja")],
                cwd=str(source_dir),
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0, result.stdout + result.stderr

        def members():
            return subprocess.check_output(
                [str(ar), "t", str(archive)], text=True
            ).splitlines()

        build()
        assert set(members()) == {"keep.c.o", "removed.c.o"}

        library.sources.remove("removed.c")
        (source_dir / "removed.c").unlink()
        # Drop the stale object file too: Ninja would not rebuild it, but a
        # real ``ar rcs`` update would still leave its member in the archive.
        removed_obj = build_dir / "obj" / "helpers" / "removed.c.o"
        if removed_obj.exists():
            removed_obj.unlink()

        build()
        assert "removed.c.o" not in members(), members()
        assert "keep.c.o" in members(), members()

    def test_archive_rule_works_without_ebuild_on_path(self, tmp_path):
        """The AR helper must not require ``import ebuild`` at build time.

        ``python -m ebuild.build.recreate_archive`` fails when ebuild is only
        reachable via cwd/PYTHONPATH (or when site-packages are disabled).
        Invoking the helper by absolute path must still succeed.
        """
        import os

        source_dir = tmp_path / "project"
        source_dir.mkdir()
        (source_dir / "lib.c").write_text("int value(void) { return 1; }\n", encoding="utf-8")

        ar = _stub_ar(tmp_path)
        config = ProjectConfig(
            name="no-import",
            version="1.0",
            source_dir=source_dir,
            targets=[
                TargetConfig(
                    name="helpers",
                    target_type="static_library",
                    sources=["lib.c"],
                )
            ],
        )
        build_dir = source_dir / "build"
        NinjaBackend(
            config, build_dir, SimpleNamespace(cc="cc", cxx="c++", ar=str(ar))
        ).generate()

        ninja = (build_dir / "build.ninja").read_text(encoding="utf-8")
        ar_rule = ninja.split("rule ar_rule\n", 1)[1].split("\nrule ", 1)[0]
        assert "recreate_archive.py" in ar_rule
        assert "-m ebuild" not in ar_rule

        from ebuild.build import recreate_archive as recreate_mod

        helper = Path(recreate_mod.__file__).resolve()
        archive = build_dir / "libhelpers.a"
        obj = build_dir / "obj" / "helpers" / "lib.o"
        obj.parent.mkdir(parents=True)
        obj.write_bytes(b"obj:lib.c")

        outside = tmp_path / "outside"
        outside.mkdir()
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONPATH"] = ""

        module_form = subprocess.run(
            [
                sys.executable,
                "-S",
                "-m",
                "ebuild.build.recreate_archive",
                str(archive),
                str(ar),
                "rcs",
                str(archive),
                str(obj),
            ],
            cwd=str(outside),
            env=env,
            capture_output=True,
            text=True,
        )
        assert module_form.returncode != 0
        assert "No module named 'ebuild'" in module_form.stderr + module_form.stdout

        path_form = subprocess.run(
            [
                sys.executable,
                "-S",
                str(helper),
                str(archive),
                str(ar),
                "rcs",
                str(archive),
                str(obj),
            ],
            cwd=str(outside),
            env=env,
            capture_output=True,
            text=True,
        )
        assert path_form.returncode == 0, path_form.stdout + path_form.stderr
        assert archive.exists()
        assert "lib.o" in archive.read_text(encoding="utf-8")

    def test_missing_archiver_preserves_existing_archive(self, tmp_path, capsys):
        """A missing `$ar` must fail without deleting a previously good archive."""
        from ebuild.build.recreate_archive import main

        archive = tmp_path / "lib.a"
        archive.write_text("stale\n", encoding="utf-8")
        code = main([str(archive), str(tmp_path / "no-such-ar"), "rcs", str(archive)])
        assert code == 1
        assert archive.exists()
        assert archive.read_text(encoding="utf-8") == "stale\n"
        assert "not found" in capsys.readouterr().err

    def test_directory_archiver_preserves_existing_archive(self, tmp_path, capsys):
        """A directory where ``ar`` was expected must not destroy a good archive."""
        from ebuild.build.recreate_archive import main

        archive = tmp_path / "lib.a"
        archive.write_text("stale\n", encoding="utf-8")
        as_dir = tmp_path / "ar-as-dir"
        as_dir.mkdir()
        code = main([str(archive), str(as_dir), "rcs", str(archive)])
        assert code == 1
        assert archive.read_text(encoding="utf-8") == "stale\n"
        assert "present but not executable" in capsys.readouterr().err

    def test_non_executable_archiver_preserves_existing_archive(self, tmp_path, capsys):
        """A present but non-executable `$ar` must not destroy a good archive."""
        import os
        import stat

        from ebuild.build.recreate_archive import main

        blocked = tmp_path / "ar-not-exec"
        blocked.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        blocked.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        if os.access(blocked, os.X_OK):
            # Windows treats readable files as executable.
            pytest.skip("os.access(X_OK) is true for readable files on this platform")

        archive = tmp_path / "lib.a"
        archive.write_text("stale\n", encoding="utf-8")
        code = main([str(archive), str(blocked), "rcs", str(archive)])
        assert code == 1
        assert archive.read_text(encoding="utf-8") == "stale\n"
        assert "present but not executable" in capsys.readouterr().err

    def test_cwd_only_archiver_is_resolved_absolutely(self, tmp_path, monkeypatch):
        """A bare archiver name that only exists in cwd must still run.

        ``os.path.isfile("ar")`` is cwd-relative, but ``subprocess.call(["ar"])``
        searches PATH and skips cwd. Resolving to an absolute path keeps the
        guard and the invoke agreeing so a good archive is not destroyed.
        """
        import os
        import stat

        from ebuild.build.recreate_archive import main

        ar_impl = tmp_path / "_ar_impl.py"
        ar_impl.write_text(
            "\n".join(
                [
                    "import pathlib, sys",
                    "op = sys.argv[1]",
                    "archive = pathlib.Path(sys.argv[2])",
                    "members = sys.argv[3:]",
                    "if op == 't':",
                    "    sys.stdout.write(",
                    "        archive.read_text(encoding='utf-8') if archive.exists() else '')",
                    "    raise SystemExit(0)",
                    "names = {pathlib.Path(m).name for m in members}",
                    "archive.write_text(",
                    "    ('\\n'.join(sorted(names)) + '\\n') if names else '',",
                    "    encoding='utf-8')",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        if os.name == "nt":
            archiver_name = "ar.bat"
            (tmp_path / archiver_name).write_text(
                f'@echo off\r\n"{sys.executable}" "{ar_impl}" %*\r\n',
                encoding="utf-8",
            )
        else:
            archiver_name = "ar"
            ar = tmp_path / archiver_name
            ar.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" "{ar_impl}" "$@"\n',
                encoding="utf-8",
            )
            ar.chmod(ar.stat().st_mode | stat.S_IEXEC)

        empty_path = tmp_path / "empty-path"
        empty_path.mkdir()
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("PATH", str(empty_path))

        archive = tmp_path / "lib.a"
        archive.write_text("stale\n", encoding="utf-8")
        obj = tmp_path / "keep.o"
        obj.write_bytes(b"obj:keep.c")

        code = main([str(archive), archiver_name, "rcs", str(archive), str(obj)])
        assert code == 0, "cwd-only archiver must run via absolute resolution"
        assert "keep.o" in archive.read_text(encoding="utf-8")
        assert "stale" not in archive.read_text(encoding="utf-8")


if __name__ == "__main__":
    unittest.main()


@pytest.mark.parametrize("shared_src", ["../common/hal.c", "../../vendor/hal.c"])
def test_parent_relative_source_stays_in_its_target_object_dir(tmp_path, shared_src):
    """Regression: ``obj/<target>/`` + ``../common/hal.c`` resolves to
    ``obj/common/hal.c.o`` -- the same file for every target that lists the
    source, and with enough ``..`` a path outside the build directory. Each
    target's object must stay inside its own ``obj/<target>/`` directory."""
    config = ProjectConfig(
        name="proj", version="1.0", source_dir=tmp_path,
        targets=[
            TargetConfig(name="lib", target_type="static_library",
                         sources=[shared_src], defines=["BUILD_LIB=1"]),
            TargetConfig(name="app", target_type="executable",
                         sources=["src/main.c", shared_src]),
        ],
    )
    build_dir = tmp_path / "_build"
    backend = NinjaBackend(config, build_dir, ResolvedToolchain())

    objects = {
        target.name: backend._object_path(target, shared_src).resolve()
        for target in config.targets
    }

    for name, obj in objects.items():
        target_dir = (build_dir / "obj" / name).resolve()
        assert target_dir in obj.parents, f"{name}: {obj} escapes {target_dir}"
        assert obj.name == "hal.c.o"
    assert objects["lib"] != objects["app"]


def _ninja_for(tmp_path, targets):
    """Generate build.ninja through the public interface and return it."""
    config = ProjectConfig(
        name="proj", version="1.0", source_dir=tmp_path, targets=targets,
    )
    build_dir = tmp_path / "_build"
    NinjaBackend(config, build_dir, ResolvedToolchain()).generate()
    return (build_dir / "build.ninja").read_text(encoding="utf-8")


def _unescape_ninja(text):
    """Invert escape_ninja_path(), then normalise separators.

    The manifest escapes `$`, ` ` and `:`, so a Windows output reads
    `C$:/...`; comparing it against a plain path fails for a reason that
    has nothing to do with what is being tested. `$` is restored last,
    mirroring the order the escaper applies.
    """
    restored = text.replace("$:", ":").replace("$ ", " ").replace("$$", "$")
    return restored.replace("\\", "/")


def _build_outputs(ninja_text):
    """Every `build <out>: cc ...` output in the manifest, in order.

    Returned unescaped and with forward slashes, so the assertions read
    the same on POSIX and Windows.
    """
    outputs = []
    for line in ninja_text.splitlines():
        if line.startswith("build ") and ": cc " in line:
            # Ninja escapes ':' as '$:', so the real separator is the
            # first unescaped one -- split on the rule marker instead.
            raw = line[len("build "):].split(": cc ", 1)[0]
            outputs.append(_unescape_ninja(raw))
    return outputs


@pytest.mark.parametrize("shared_src", ["../common/hal.c", "../../vendor/hal.c"])
def test_generated_manifest_keeps_objects_in_their_target_dir(tmp_path, shared_src):
    """Regression (review of #201): the object-path rule was asserted by
    calling the private helper, so a fault in how _write_ninja() used it
    would not have been caught. TESTING.md: test through the public
    interface. This generates the manifest and reads the rules back."""
    ninja = _ninja_for(tmp_path, [
        TargetConfig(name="lib", target_type="static_library",
                     sources=[shared_src], defines=["BUILD_LIB=1"]),
        TargetConfig(name="app", target_type="executable",
                     sources=["src/main.c", shared_src]),
    ])
    outputs = _build_outputs(ninja)

    # Distinct rules, so ninja has no "multiple rules generate" conflict.
    assert len(outputs) == len(set(outputs)) == 3

    lib_objs = [o for o in outputs if "/obj/lib/" in o]
    app_objs = [o for o in outputs if "/obj/app/" in o]
    assert len(lib_objs) == 1 and len(app_objs) == 2

    # Nothing escaped its target directory, and no '..' survived.
    for out in outputs:
        assert "/obj/" in out, out
        assert ".." not in out.split("/obj/", 1)[1]
    assert any(o.endswith("hal.c.o") for o in lib_objs)


def test_an_absolute_source_stays_in_its_target_object_dir(tmp_path):
    """Regression (review of #201): both parametrised cases were relative,
    so `source.anchor` was false in each and the root-dropping branch was
    never exercised. An absolute source must not discard the build dir."""
    absolute_src = str(Path(tmp_path) / "vendor" / "hal.c")
    ninja = _ninja_for(tmp_path, [
        TargetConfig(name="lib", target_type="static_library", sources=[absolute_src]),
        TargetConfig(name="app", target_type="executable",
                     sources=["src/main.c", absolute_src]),
    ])
    outputs = _build_outputs(ninja)
    build_dir = str(tmp_path / "_build").replace("\\", "/")

    assert len(outputs) == len(set(outputs)) == 3
    for out in outputs:
        assert out.startswith(build_dir), f"{out} escapes {build_dir}"
    assert any(o.startswith(f"{build_dir}/obj/lib/") and o.endswith("hal.c.o")
               for o in outputs)
    assert any(o.startswith(f"{build_dir}/obj/app/") and o.endswith("hal.c.o")
               for o in outputs)


@pytest.mark.parametrize("bad_src", ["", ".", "/"])
def test_a_source_that_names_no_file_is_a_config_error(tmp_path, bad_src):
    """Regression (review of #201): dropping the root or rewriting '..'
    can leave no path components at all, and taking the last one was an
    IndexError traceback out of backend generation."""
    with pytest.raises(ConfigError, match="names no file"):
        _ninja_for(tmp_path, [
            TargetConfig(name="app", target_type="executable", sources=[bad_src]),
        ])


@pytest.mark.parametrize("pair", [
    ("../common/hal.c", "__/common/hal.c"),
    ("/common/hal.c", "common/hal.c"),
])
def test_two_sources_sharing_one_object_is_a_config_error(tmp_path, pair):
    """Regression (review of #201): mapping sources into the target's
    object directory is not injective, so two sources could claim one
    object. Ninja then refuses the whole manifest with "multiple rules
    generate <obj>", naming the object and not the two sources. Report the
    real cause instead."""
    with pytest.raises(ConfigError, match="would share one object file"):
        _ninja_for(tmp_path, [
            TargetConfig(name="app", target_type="executable", sources=list(pair)),
        ])


def test_the_same_source_listed_by_two_targets_is_still_allowed(tmp_path):
    """The control: object paths are namespaced per target, so sharing a
    source between targets is legitimate and must not trip the check."""
    ninja = _ninja_for(tmp_path, [
        TargetConfig(name="lib", target_type="static_library", sources=["hal.c"]),
        TargetConfig(name="app", target_type="executable", sources=["hal.c"]),
    ])
    outputs = _build_outputs(ninja)
    assert len(outputs) == len(set(outputs)) == 2


def test_generate_resolves_each_target_once(tmp_path, monkeypatch):
    """build.ninja and compile_commands.json share one per-target plan.
    Object paths and cflags used to be computed separately for each file,
    which doubled generation time on large projects."""
    targets = [
        TargetConfig(name="lib", target_type="static_library", sources=["a.c", "b.c"]),
        TargetConfig(name="app", target_type="executable", sources=["m.c"],
                     depends=["lib"]),
    ]
    calls = {"objects": [], "cflags": []}
    real_objects = NinjaBackend._target_object_paths
    real_cflags = NinjaBackend._resolve_target_cflags

    def count_objects(self, target):
        calls["objects"].append(target.name)
        return real_objects(self, target)

    def count_cflags(self, target):
        calls["cflags"].append(target.name)
        return real_cflags(self, target)

    monkeypatch.setattr(NinjaBackend, "_target_object_paths", count_objects)
    monkeypatch.setattr(NinjaBackend, "_resolve_target_cflags", count_cflags)

    ninja = _ninja_for(tmp_path, targets)

    assert calls == {"objects": ["lib", "app"], "cflags": ["lib", "app"]}
    # Both outputs still carry every object.
    db = json.loads((tmp_path / "_build" / "compile_commands.json").read_text())
    assert [entry["file"] for entry in db] == ["a.c", "b.c", "m.c"]
    for entry in db:
        obj = entry["command"].rsplit(" -o ", 1)[1]
        assert escape_ninja_path(obj) in ninja


def test_object_clash_writes_neither_file(tmp_path):
    """A clash is still reported before anything is written."""
    with pytest.raises(ConfigError, match="would share one object file"):
        _ninja_for(tmp_path, [
            TargetConfig(name="ok", target_type="executable", sources=["m.c"]),
            TargetConfig(name="bad", target_type="executable",
                         sources=["../x.c", "__/x.c"]),
        ])
    assert not (tmp_path / "_build" / "build.ninja").exists()
    assert not (tmp_path / "_build" / "compile_commands.json").exists()
