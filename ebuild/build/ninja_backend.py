# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Ninja build file generator for ebuild.

Generates build.ninja and compile_commands.json from a ProjectConfig.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from ebuild.build.layout import executable_output_path
from ebuild.core.config import ConfigError


@dataclass
class PackagePaths:
    """Resolved paths for an installed package (headers, libs)."""

    include_dirs: List[Path] = field(default_factory=list)
    lib_dirs: List[Path] = field(default_factory=list)
    libraries: List[str] = field(default_factory=list)


# Flags that explicitly control PIC generation. PIE is intentionally excluded:
# its output is suitable for executables, not shared libraries.
_PIC_FLAGS = {"-fPIC", "-fpic", "-fno-pic", "-fno-PIC"}
_PIE_FLAGS = {"-fPIE", "-fpie", "-fno-pie", "-fno-PIE"}
_POSITION_INDEPENDENCE_FLAGS = _PIC_FLAGS | _PIE_FLAGS


def _shared_flag() -> str:
    """The flag that makes the compiler driver emit a shared object.

    macOS links dynamic libraries with -dynamiclib; ELF platforms use
    -shared. It lives on the rule rather than on each edge so a
    shared_library target cannot be emitted without it.
    """
    return "-dynamiclib" if sys.platform == "darwin" else "-shared"


def escape_ninja_path(path) -> str:
    """Escape a path for use inside a Ninja build statement.

    Ninja's lexer ends the output list at the first unescaped ``:`` and splits
    on unescaped spaces, so a Windows drive letter or a directory containing a
    space does not raise an error -- it silently parses into several wrong
    targets. ``C:\\Users\\Jane Doe\\build\\app.o`` becomes four targets
    (``C``, ``...\\Jane``, ``Doe``, ``build\\app.o``) instead of one.

    ``$`` is replaced first: the space and colon replacements introduce ``$``
    characters that must not be escaped again.

    Only the manifest needs this. Ninja shell-quotes ``$in``/``$out`` itself
    when it builds the command line, so an escaped path still reaches the
    compiler as a single argument.
    """
    return str(path).replace("$", "$$").replace(" ", "$ ").replace(":", "$:")


class NinjaBackend:
    """Generate build.ninja from a ProjectConfig and resolved toolchain.

    Args:
        config: The ProjectConfig describing targets and dependencies.
        build_dir: Output directory for build artifacts.
        toolchain: A ResolvedToolchain with compiler paths.
        package_paths: Optional dict of package name → PackagePaths.
    """

    def __init__(
        self,
        config,
        build_dir: Path,
        toolchain,
        package_paths: Optional[Dict[str, PackagePaths]] = None,
    ) -> None:
        self.config = config
        self.build_dir = build_dir
        self.toolchain = toolchain
        self.package_paths = package_paths or {}
        # Static libraries linked into a shared library; set by generate().
        self._pic_archives: Set[str] = set()

    def generate(self) -> None:
        """Generate build.ninja and compile_commands.json."""
        self.build_dir.mkdir(parents=True, exist_ok=True)
        static_libs = self._static_libraries()
        self._pic_archives = {
            name
            for target in self.config.targets
            if target.target_type == "shared_library"
            for name in self._static_dependencies(target, static_libs)
        }
        self._write_ninja()
        self._write_compile_commands()

    def _get_toolchain_cflags(self) -> List[str]:
        """Return toolchain-level cflags including sysroot.

        Extracted to avoid duplicating sysroot/cflags logic across
        _write_ninja() and _write_compile_commands().
        """
        cflags = list(getattr(self.toolchain, "cflags", []))
        sysroot = getattr(self.toolchain, "sysroot", None)
        if sysroot:
            cflags.append(f"--sysroot={sysroot}")
        return cflags

    def _get_toolchain_ldflags(self) -> List[str]:
        """Return toolchain-level ldflags including sysroot."""
        ldflags = list(getattr(self.toolchain, "ldflags", []))
        sysroot = getattr(self.toolchain, "sysroot", None)
        if sysroot:
            ldflags.append(f"--sysroot={sysroot}")
        return ldflags

    def _resolve_target_cflags(self, target) -> List[str]:
        """Resolve all cflags for a target (toolchain + target + packages).

        Combines toolchain flags, target-specific flags, include paths,
        defines, and package include directories into a single list. Shared
        library sources default to position-independent code unless the target
        or toolchain explicitly selects a PIC policy, and so do those of a
        static library that a shared library links: its objects end up inside
        the shared object.

        Args:
            target: A TargetConfig with cflags, includes, defines, and uses.

        Returns:
            Combined list of compiler flags for this target.
        """
        cflags = self._get_toolchain_cflags() + list(target.cflags)
        for inc in target.includes:
            cflags.append(f"-I{inc}")
        for define in target.defines:
            cflags.append(f"-D{define}")

        for pkg_name in target.uses:
            pkg = self.package_paths.get(pkg_name)
            if pkg:
                for inc_dir in pkg.include_dirs:
                    cflags.append(f"-I{inc_dir}")

        if (
            target.target_type == "shared_library"
            or target.name in self._pic_archives
        ):
            effective_flag = None
            for flag in reversed(cflags):
                if flag in _POSITION_INDEPENDENCE_FLAGS:
                    effective_flag = flag
                    break
            if effective_flag not in _PIC_FLAGS:
                cflags.append("-fPIC")

        return cflags

    def _object_path(self, target, src: str) -> Path:
        """Object file path for *src* as compiled by *target*.

        Object paths are namespaced by target name. Two targets may legitimately
        list the same source: a library and a test binary sharing a helper, or
        one source built twice with different defines. Each needs its own
        object, because each compiles with its own cflags. Keying only on the
        source made both targets claim one output, which ninja rejects with
        "multiple rules generate ...".

        Keep the source extension too: start.c and start.S in one target
        must produce start.c.o and start.S.o rather than sharing start.o.

        Example:
            >>> backend._object_path(target, "src/main.c")   # target.name == "app"
            PosixPath('_build/obj/app/src/main.c.o')

        The object must stay inside ``obj/<target>/``. A ``..`` component
        becomes ``__`` (as CMake names them) and a root or drive is dropped:
        joined verbatim, ``../common/hal.c`` resolved to
        ``obj/common/hal.c.o`` for every target listing it, and an absolute
        source discarded the build directory altogether.

        Raises:
            ConfigError: if *src* names no file (``""``, ``"."``, ``"/"``).
                Indexing the last component of an empty path was an
                IndexError traceback out of backend generation.
        """
        source = Path(src)
        parts = source.parts[1:] if source.anchor else source.parts
        parts = tuple("__" if part == ".." else part for part in parts)
        if not parts:
            raise ConfigError(
                f"Target '{target.name}' lists a source that names no file: "
                f"{src!r}. Every source must be a path to a file."
            )
        return self.build_dir.joinpath("obj", target.name, *parts[:-1], parts[-1] + ".o")

    def _target_object_paths(self, target) -> List[Path]:
        """Object paths for *target*'s sources, in order.

        _object_path() maps a source into ``obj/<target>/`` by dropping any
        root and rewriting ``..`` as ``__``. That keeps every object inside
        the target's directory, but it is deliberately not injective: it is
        a readable, stable mirror of the source tree, and making it
        collision-proof would require an escaping scheme that no longer
        reads like the source path.

        Two sources can therefore land on one object -- ``../common/hal.c``
        and ``__/common/hal.c``, or ``/common/hal.c`` and ``common/hal.c``.
        Left alone, ninja refuses the whole manifest with "multiple rules
        generate ...", naming the object rather than the two sources that
        produced it. This reports the real cause instead.
        """
        objects = [self._object_path(target, src) for src in target.sources]
        counts = Counter(objects)
        for obj, count in counts.items():
            if count == 1:
                continue
            clashing = [
                src for src, path in zip(target.sources, objects) if path == obj
            ]
            raise ConfigError(
                f"Target '{target.name}' has sources that would share one "
                f"object file {str(obj)!r}: {', '.join(repr(s) for s in clashing)}. "
                f"Paths outside the source directory are mapped into the "
                f"target's object directory ('..' becomes '__', a leading "
                f"'/' is dropped), so these become the same path. Rename or "
                f"relocate one of them."
            )
        return objects

    def _static_libraries(self) -> Dict[str, Any]:
        """The static_library targets by name."""
        return {
            t.name: t for t in self.config.targets
            if t.target_type == "static_library"
        }

    @staticmethod
    def _static_dependencies(target, static_libs: Dict[str, Any]) -> List[str]:
        """Names of the static libraries *target* must link, in link order.

        An archive does not contain the archives it depends on, so a library
        reached only through another one has to be on the command line too.
        The linker reads archives left to right and takes only what is
        unresolved so far, so each library comes before the ones it needs;
        unrelated libraries keep their ``depends`` order.

        A name listed more than once in the target's own ``depends`` keeps
        its repeats at the end, which is how two archives that need each
        other are linked.
        """
        finished: List[str] = []
        seen = {target.name}

        def visit(name: str) -> None:
            if name in seen or name not in static_libs:
                return
            seen.add(name)
            for dep_name in reversed(static_libs[name].depends):
                visit(dep_name)
            finished.append(name)

        for name in reversed(list(dict.fromkeys(target.depends))):
            visit(name)

        repeats = [
            name for i, name in enumerate(target.depends)
            if name in static_libs and name in target.depends[:i]
        ]
        return finished[::-1] + repeats

    def _write_ninja(self) -> None:
        """Write the build.ninja file."""
        ninja_path = self.build_dir / "build.ninja"
        # Invoke recreate_archive.py by absolute path so Ninja does not need
        # `ebuild` on sys.path (cwd/PYTHONPATH checkouts, not only installs).
        # Quote for the shell Ninja will use, and escape `$` so Ninja does not
        # treat path fragments as variables.
        helper = Path(__file__).with_name("recreate_archive.py")
        archive_command = (
            subprocess.list2cmdline([sys.executable, str(helper)])
            if sys.platform == "win32"
            else f"{shlex.quote(sys.executable)} {shlex.quote(str(helper))}"
        ).replace("$", "$$")
        lines = [
            f"# Generated by ebuild",
            f"cc = {self.toolchain.cc}",
            f"cxx = {self.toolchain.cxx}",
            f"ar = {self.toolchain.ar}",
            "",
            "rule cc",
            "  command = $cc $cflags -MMD -MF $out.d -c $in -o $out",
            "  description = CC $out",
            "  depfile = $out.d",
            "  deps = gcc",
            "",
            "rule link",
            "  command = $cc $ldflags $in -o $out $libs",
            "  description = LINK $out",
            "",
            "rule ar_rule",
            # `ar rcs` replaces named members but keeps omitted ones, so an
            # incremental rebuild after removing a source can leave its .o in
            # the archive. recreate_archive deletes $out first. A path-based
            # helper keeps this portable (no `rm`) without requiring `import
            # ebuild` at build time.
            f"  command = {archive_command} $out $ar rcs $out $in",
            "  description = AR $out",
            "",
            # A shared_library edge names this rule. Without the rule the
            # generated build.ninja referenced an undefined rule and ninja
            # refused the whole file.
            "rule link_shared",
            f"  command = $cc {_shared_flag()} $ldflags $in -o $out $libs",
            "  description = LINK_SHARED $out",
            "",
        ]

        toolchain_ldflags = self._get_toolchain_ldflags()

        # Built once so linking an executable does not rescan every target for
        # each name in its `depends`. A count, not a set, keeps the output
        # identical even when two static libraries share a name.
        static_lib_counts = Counter(
            t.name for t in self.config.targets if t.target_type == "static_library"
        )
        static_libs = self._static_libraries()

        for target in self.config.targets:
            cflags = self._resolve_target_cflags(target)
            cflags_line = f"  cflags = {' '.join(cflags)}" if cflags else None

            # Internal library dependencies. Only linked outputs use them: an
            # archive is built from its own objects alone.
            dep_archives = []
            if target.target_type != "static_library":
                for dep_name in self._static_dependencies(target, static_libs):
                    dep_archives.extend(
                        [escape_ninja_path(self.build_dir / f"lib{dep_name}.a")]
                        * static_lib_counts[dep_name]
                    )

            obj_files = []
            for src, obj_path in zip(target.sources, self._target_object_paths(target)):
                obj = escape_ninja_path(obj_path)
                obj_files.append(obj)
                lines.append(
                    f"build {obj}: cc {escape_ninja_path(src)}"
                )
                if cflags_line:
                    lines.append(cflags_line)
                lines.append("")

            if target.target_type in ("executable", "test"):
                ldflags = toolchain_ldflags + list(target.ldflags)
                libs = []
                for pkg_name in target.uses:
                    pkg = self.package_paths.get(pkg_name)
                    if pkg:
                        for lib_dir in pkg.lib_dirs:
                            ldflags.append(f"-L{lib_dir}")
                        for lib in pkg.libraries:
                            libs.append(f"-l{lib}")

                link_inputs = obj_files + dep_archives
                out = escape_ninja_path(
                    executable_output_path(self.build_dir, target.name))
                lines.append(
                    f"build {out}: link " f"{' '.join(link_inputs)}"
                )
                if ldflags:
                    lines.append(f"  ldflags = {' '.join(ldflags)}")
                if libs:
                    lines.append(f"  libs = {' '.join(libs)}")
            elif target.target_type in ("static_library", "shared_library"):
                if target.target_type == "static_library":
                    ext = ".a"
                elif sys.platform == "win32":
                    ext = ".dll"
                elif sys.platform == "darwin":
                    ext = ".dylib"
                else:
                    ext = ".so"
                out = escape_ninja_path(self.build_dir / f"lib{target.name}{ext}")

                if target.target_type == "static_library":
                    lines.append(f"build {out}: ar_rule " f"{' '.join(obj_files)}")
                else:
                    # Shared libraries need the same -L/-l wiring executables
                    # get, which the rule preamble alone does not supply. The
                    # "build a shared object" flag itself lives in the
                    # link_shared rule, so it must not be repeated here.
                    ldflags = toolchain_ldflags + list(target.ldflags)
                    libs = []
                    for pkg_name in target.uses:
                        pkg = self.package_paths.get(pkg_name)
                        if pkg:
                            for lib_dir in pkg.lib_dirs:
                                ldflags.append(f"-L{lib_dir}")
                            for lib in pkg.libraries:
                                libs.append(f"-l{lib}")

                    link_inputs = obj_files + dep_archives
                    lines.append(f"build {out}: link_shared " f"{' '.join(link_inputs)}")
                    if ldflags:
                        lines.append(f"  ldflags = {' '.join(ldflags)}")
                    if libs:
                        lines.append(f"  libs = {' '.join(libs)}")

            lines.append("")

        ninja_path.write_text("\n".join(lines), encoding="utf-8")

    def _write_compile_commands(self) -> None:
        """Write compile_commands.json for IDE integration."""
        commands = []
        source_dir = str(self.config.source_dir.resolve())

        for target in self.config.targets:
            cflags = self._resolve_target_cflags(target)

            flags_str = f" {' '.join(cflags)}" if cflags else ""
            for src, obj in zip(target.sources, self._target_object_paths(target)):
                # A source shared by two targets yields two entries, which the
                # compilation database format allows. The -o keeps them
                # distinguishable, and matches what ninja actually runs.
                commands.append({
                    "directory": source_dir,
                    "command": f"{self.toolchain.cc}{flags_str} -c {src} -o {obj}",
                    "file": src,
                })

        cc_path = self.build_dir / "compile_commands.json"
        cc_path.write_text(json.dumps(commands, indent=2), encoding="utf-8")
