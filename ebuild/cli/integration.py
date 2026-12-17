# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Integration build + QEMU test commands for ebuild.

Provides CLI commands to:
  - Build all 6 EoS packages together (eos, eboot, eni, eai, eipc, ebuild)
  - Assemble a rootfs with all built libraries
  - Boot the image on QEMU and validate via serial output
"""

from __future__ import annotations

import gzip
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import click

from ebuild.cli.logger import Logger
from ebuild.system.rootfs import RootfsBuilder, write_target_text
from ebuild import __version__


# Default sibling repo names and their build configs
REPOS = {
    "eos":   {"cmake_flag": "-DEOS_BUILD_TESTS=OFF",   "lang": "c"},
    "eboot": {"cmake_flag": "-DEBLDR_BUILD_TESTS=OFF",  "lang": "c"},
    "eni":   {"cmake_flag": "-DENI_BUILD_TESTS=OFF",    "lang": "c"},
    "eai":   {"cmake_flag": "-DEAI_BUILD_TESTS=OFF",    "lang": "c"},
    "eipc":  {"cmake_flag": "",                          "lang": "go", "sdk_subdir": "sdk/c"},
}

QEMU_ARCHS: Dict[str, Dict[str, Any]] = {
    "x86_64": {
        "bin": "qemu-system-x86_64",
        "args": ["-machine", "q35", "-cpu", "qemu64", "-m", "512",
                 "-nographic", "-no-reboot", "-serial", "stdio"],
        "console": "ttyS0",
    },
    "aarch64": {
        "bin": "qemu-system-aarch64",
        "args": ["-machine", "virt", "-cpu", "cortex-a57", "-m", "512",
                 "-nographic", "-no-reboot", "-serial", "stdio"],
        "console": "ttyAMA0",
    },
    "riscv64": {
        "bin": "qemu-system-riscv64",
        "args": ["-machine", "virt", "-m", "512",
                 "-nographic", "-no-reboot", "-serial", "stdio", "-bios", "none"],
        "console": "ttyS0",
    },
}


def _find_workspace(start: Path) -> Path:
    """Walk up from start to find the EoS workspace root (parent of all repos)."""
    # If start contains sibling repos, it's the workspace
    if (start / "eos").is_dir() or (start / "ebuild").is_dir():
        return start
    # If start IS a repo, go up one level
    if (start / "build.yaml").exists() or (start / "pyproject.toml").exists():
        parent = start.parent
        if (parent / "eos").is_dir() or (parent / "ebuild").is_dir():
            return parent
    # Try common layout: EoS/ contains all repos
    for p in [start, start.parent, start.parent.parent]:
        count = sum(1 for r in REPOS if (p / r).is_dir())
        if count >= 3:
            return p
    return start


def _find_repos(workspace: Path) -> Dict[str, Path]:
    """Locate repos via DepsManager cache, then fall back to sibling dirs."""
    found = {}

    try:
        from ebuild.deps.manager import DepsManager
        mgr = DepsManager()
        for name in REPOS:
            resolved = mgr.get_repo_path(name, project_dir=workspace)
            if resolved:
                found[name] = resolved
    except Exception:
        pass

    # Fall back to sibling directories for any repos not yet found
    # Try multiple casings for case-sensitive filesystems (Linux)
    _CASE_VARIANTS = {"eboot": ["eboot", "eBoot"], "eos": ["eos"], "eni": ["eni", "eNI"],
                      "eai": ["eai", "eAI"], "eipc": ["eipc", "eIPC"]}
    for name in REPOS:
        if name not in found:
            for variant in _CASE_VARIANTS.get(name, [name]):
                repo_dir = workspace / variant
                if repo_dir.is_dir():
                    found[name] = repo_dir
                    break

    return found


def _cmake_build(repo_dir: Path, build_dir: Path, extra_flags: str,
                 log: Logger, subdir: Optional[str] = None) -> bool:
    """Run cmake configure + build for a C repo."""
    source = repo_dir / subdir if subdir else repo_dir
    cmake_lists = source / "CMakeLists.txt"
    if not cmake_lists.exists():
        log.warning(f"  No CMakeLists.txt in {source}")
        return False

    build_path = build_dir / (repo_dir.name + ("-" + subdir.replace("/", "-") if subdir else ""))

    # Configure
    cmd = ["cmake", "-B", str(build_path), "-S", str(source)]
    if extra_flags:
        for flag in extra_flags.split():
            cmd.append(flag)

    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        log.error(f"  cmake configure failed: {result.stderr.decode(errors='replace')[:200]}")
        return False

    # Build
    result = subprocess.run(["cmake", "--build", str(build_path)], capture_output=True)
    if result.returncode != 0:
        log.error(f"  cmake build failed: {result.stderr.decode(errors='replace')[:200]}")
        return False

    return True


def _collect_libraries(build_dir: Path, repos: Dict[str, Path]) -> List[Path]:
    """Find all .a static libraries produced by the builds."""
    libs: List[Path] = []
    for repo_dir in repos.values():
        # _cmake_build names build dirs after repo_dir.name, not the key.
        repo_build = build_dir / repo_dir.name
        if repo_build.exists():
            libs.extend(repo_build.rglob("*.a"))
        # Also check eipc SDK subdir
        sdk_build = build_dir / f"{repo_dir.name}-sdk-c"
        if sdk_build.exists():
            libs.extend(sdk_build.rglob("*.a"))
    return libs


def _build_rootfs(build_dir: Path, libs: List[Path], trigger: str,
                  log: Logger) -> Path:
    """Assemble EoS rootfs with libraries and test scripts."""
    rootfs_builder = RootfsBuilder(build_dir)
    rootfs = rootfs_builder.assemble(
        init_system="busybox",
        hostname="eos-qemu",
        users=[{"name": "eos", "shell": "/bin/sh"}],
    )

    # Install libraries
    lib_dir = rootfs / "usr" / "lib"
    lib_dir.mkdir(parents=True, exist_ok=True)
    for lib in libs:
        shutil.copy2(str(lib), str(lib_dir / lib.name))

    # EoS release info
    write_target_text(
        rootfs / "etc" / "eos-release",
        f"EOS_VERSION=0.1.0\n"
        f"EOS_BUILD=ebuild-integration\n"
        f"TRIGGER_REPO={trigger}\n",
    )

    # QEMU test script
    test_script = rootfs / "etc" / "init.d" / "S99_qemu_test"
    write_target_text(
        test_script,
        "#!/bin/sh\n"
        "echo '════ EoS QEMU Sanity Test ════'\n"
        "echo \"EoS booted successfully\"\n"
        "cat /etc/eos-release 2>/dev/null\n"
        "echo \"Arch: $(uname -m)\"\n"
        "echo \"Kernel: $(uname -r)\"\n"
        "echo '── Libraries ──'\n"
        "ls /usr/lib/lib*.a 2>/dev/null | head -20 || echo '(none)'\n"
        "echo 'TEST_PASSED=true'\n"
        "echo '════════════════════════════════'\n"
        "poweroff -f 2>/dev/null || reboot -f\n",
    )
    if os.name != "nt":
        test_script.chmod(0o755)

    return rootfs


def _newc_padding(length: int) -> bytes:
    """Return the zero padding needed to align *length* to four bytes."""
    return b"\0" * (-length % 4)


def _newc_mode(metadata, source) -> int:
    """Return a POSIX file type and mode suitable for a ``newc`` record.

    Windows reports regular files as non-executable even when they are shell
    scripts or cross-compiled ELF binaries. Use conservative archive defaults
    there and restore the execute bits only when file contents identify an
    executable format. POSIX hosts retain the source mode unchanged.

    *source* is the regular file opened for reading, or None. It is always
    open for a regular file on Windows, where it is read here; elsewhere it
    is open only when the caller copies the file's data, and is not read
    here. It is left at offset 0 so the caller can copy the data from it.
    """
    mode = metadata.st_mode
    if os.name != "nt":
        return mode
    if stat.S_ISDIR(mode):
        return stat.S_IFDIR | 0o755
    if stat.S_ISLNK(mode):
        return stat.S_IFLNK | 0o777
    if not stat.S_ISREG(mode):
        return mode

    permissions = 0o644 if mode & stat.S_IWRITE else 0o444
    magic = source.read(4)
    source.seek(0)
    if magic.startswith(b"#!") or magic == b"\x7fELF":
        permissions |= 0o111
    return stat.S_IFREG | permissions


def _write_newc_entry(
    out, path: Path, name: str, metadata, inode: int, include_data: bool
) -> None:
    """Write one filesystem object as a ``newc`` cpio record.

    A regular file is opened once, and only when it must be read: on
    Windows to sniff its mode, and anywhere to copy its data. Windows used
    to open every non-empty file twice, once for each.
    """
    is_regular = stat.S_ISREG(metadata.st_mode)
    if is_regular and (
        os.name == "nt" or (include_data and metadata.st_size)
    ):
        with path.open("rb") as source:
            _write_newc_record(
                out, path, name, metadata, inode, include_data, source
            )
    else:
        _write_newc_record(out, path, name, metadata, inode, include_data, None)


def _write_newc_record(
    out, path: Path, name: str, metadata, inode: int, include_data: bool, source
) -> None:
    """_write_newc_entry() with the regular file *source* already open, or None."""
    mode = _newc_mode(metadata, source)
    inline_data = None

    if stat.S_ISREG(mode):
        file_size = metadata.st_size if include_data else 0
    elif stat.S_ISLNK(mode):
        inline_data = os.fsencode(os.readlink(path))
        file_size = len(inline_data)
    elif stat.S_ISDIR(mode):
        file_size = 0
    else:
        raise ValueError(f"Unsupported initramfs file type: {path}")

    encoded_name = os.fsencode(name) + b"\0"
    fields = (
        inode,
        mode,
        getattr(metadata, "st_uid", 0),
        getattr(metadata, "st_gid", 0),
        max(metadata.st_nlink, 1),
        int(metadata.st_mtime),
        file_size,
        0, 0, 0, 0,
        len(encoded_name),
        0,
    )
    header = b"070701" + b"".join(
        f"{value & 0xFFFFFFFF:08x}".encode("ascii") for value in fields
    )
    out.write(header)
    out.write(encoded_name)
    out.write(_newc_padding(len(header) + len(encoded_name)))

    if inline_data is not None:
        out.write(inline_data)
    elif file_size:
        shutil.copyfileobj(source, out)
    out.write(_newc_padding(file_size))


def _write_newc_trailer(out, inode: int) -> None:
    """Terminate a ``newc`` archive with its required trailer record."""
    name = b"TRAILER!!!\0"
    fields = (inode, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(name), 0)
    header = b"070701" + b"".join(
        f"{value:08x}".encode("ascii") for value in fields
    )
    out.write(header)
    out.write(name)
    out.write(_newc_padding(len(header) + len(name)))


def _create_initramfs(rootfs: Path, build_dir: Path) -> Path:
    """Create a gzip-compressed ``newc`` initramfs from *rootfs*.

    The serializer is intentionally self-contained: relying on a
    ``find | cpio | gzip`` subprocess pipeline made integration builds depend
    on three Unix executables and made the function unusable on Windows.
    """
    if not rootfs.is_dir():
        raise ValueError(f"Rootfs directory does not exist: {rootfs}")

    initramfs = build_dir / "initramfs.cpio.gz"
    # Archive names are sliced off the sorted POSIX spelling: rglob() builds
    # every path by joining onto rootfs, so the text after rootfs's own
    # spelling is the relative name. Path.relative_to() costs far more per
    # call on Windows, where it case-folds every part; it is kept for a
    # rootfs spelled without that prefix ("." or a drive root).
    root_prefix = rootfs.as_posix() + "/"
    entries = [(rootfs, ".")]
    for posix, path in sorted((p.as_posix(), p) for p in rootfs.rglob("*")):
        if posix.startswith(root_prefix):
            relative_name = posix[len(root_prefix):]
        else:
            relative_name = path.relative_to(rootfs).as_posix()
        entries.append((path, f"./{relative_name}"))
    hardlink_inodes: Dict[Optional[Tuple[int, int]], int] = {}
    hardlink_data_written = set()
    next_inode = 1

    with gzip.GzipFile(filename=str(initramfs), mode="wb", mtime=0) as out:
        for path, name in entries:
            metadata = path.lstat()
            hardlink_key = None
            if stat.S_ISREG(metadata.st_mode) and metadata.st_nlink > 1:
                hardlink_key = (metadata.st_dev, metadata.st_ino)

            inode = hardlink_inodes.get(hardlink_key)
            if inode is None:
                inode = next_inode
                next_inode += 1
                if hardlink_key is not None:
                    hardlink_inodes[hardlink_key] = inode

            include_data = (
                hardlink_key is None or hardlink_key not in hardlink_data_written
            )
            _write_newc_entry(
                out, path, name, metadata, inode, include_data
            )
            if hardlink_key is not None:
                hardlink_data_written.add(hardlink_key)
        _write_newc_trailer(out, next_inode)

    return initramfs


def _find_kernel(arch: str) -> Optional[Path]:
    """Find a kernel image for the given architecture."""
    if arch == "x86_64" and os.name != "nt":
        import glob
        kernels = glob.glob("/boot/vmlinuz*")
        if kernels:
            return Path(kernels[0])
    return None


def _boot_qemu(arch: str, kernel: Path, initramfs: Path,
               timeout: int, log: Logger) -> List[str]:
    """Boot QEMU and capture serial output. Returns output lines."""
    cfg = QEMU_ARCHS.get(arch)
    if not cfg:
        log.error(f"Unknown architecture: {arch}")
        return []

    cmd = [cfg["bin"]] + cfg["args"]
    cmd += ["-kernel", str(kernel), "-initrd", str(initramfs)]
    cmd += ["-append", f"console={cfg['console']} root=/dev/ram0 init=/etc/init.d/rcS panic=5"]

    log.step(f"Booting QEMU {arch}...")
    log.debug(f"  cmd: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout,
            text=True,
            # What a guest prints to its serial console is the guest's, and
            # has nothing to do with the build host's locale. Without an
            # explicit encoding text=True decodes with the host's preferred
            # one and with errors="strict", so a single byte the guest emits
            # that the host cannot decode raises UnicodeDecodeError out of
            # _boot_qemu -- neither except clause below catches it. Fixing
            # both here also keeps this path and the timeout path below
            # decoding identically, which they did not.
            encoding="utf-8",
            errors="replace",
        )
        lines = result.stdout.splitlines() + result.stderr.splitlines()
    except subprocess.TimeoutExpired as e:
        # A guest that never powers off ends here, and what it printed is the
        # only record of how far it got. On POSIX the partial output is bytes
        # even with text=True; only the Windows path re-collects it as str.
        lines = []
        for captured in (e.stdout, e.stderr):
            if captured is None:
                continue
            # A separate name, not a rebind: TimeoutExpired.stdout is typed
            # bytes, so assigning the decoded str back to it is a type error.
            text = (
                captured.decode("utf-8", errors="replace")
                if isinstance(captured, bytes)
                else captured
            )
            lines += text.splitlines()
    except FileNotFoundError:
        log.error(f"  {cfg['bin']} not found. Install QEMU.")
        return []

    return lines


# ═══════════════════════════════════════════════════════════════
#  CLI Commands
# ═══════════════════════════════════════════════════════════════

def register_commands(cli_group: click.Group) -> None:
    """Register integration + qemu commands with the main CLI group."""

    @cli_group.command()
    @click.option("--workspace", default=None, type=click.Path(exists=True),
                  help="EoS workspace root (auto-detected if omitted).")
    @click.option("--build-dir", default="_integration_build", type=click.Path(),
                  help="Build output directory.")
    @click.option("--with-tests", is_flag=True, help="Also build with tests enabled.")
    @click.pass_obj
    def integration(log: Logger, workspace: Optional[str], build_dir: str,
                    with_tests: bool) -> None:
        """Build all EoS packages together (eos, eboot, eni, eai, eipc).

        Auto-detects sibling repos in the workspace, builds each with CMake,
        assembles rootfs with all libraries, and creates an initramfs.

        Examples:

            ebuild integration

            ebuild integration --workspace /path/to/EoS

            ebuild integration --with-tests
        """
        log.header("ebuild — Integration Build")

        ws = Path(workspace) if workspace else _find_workspace(Path.cwd())
        log.info(f"Workspace: {ws}")

        repos = _find_repos(ws)
        if not repos:
            log.error("No EoS repos found. Run from the EoS workspace or use --workspace.")
            raise SystemExit(1)

        log.info(f"Found {len(repos)} repos: {', '.join(repos.keys())}")
        build_path = Path(build_dir)
        build_path.mkdir(parents=True, exist_ok=True)

        # Build each repo
        built = 0
        for name, repo_dir in repos.items():
            cfg = REPOS.get(name, {})
            lang = cfg.get("lang", "c")

            if lang == "go":
                # Build C SDK subdirectory
                sdk_sub = cfg.get("sdk_subdir")
                if sdk_sub:
                    log.step(f"Building {name} C SDK...")
                    ok = _cmake_build(repo_dir, build_path, "", log, subdir=sdk_sub)
                    if ok:
                        log.success(f"  {name} C SDK ✓")
                        built += 1
                    else:
                        log.warning(f"  {name} C SDK — skipped")
                continue

            flags = cfg.get("cmake_flag", "")
            if with_tests:
                flags = flags.replace("=OFF", "=ON")

            log.step(f"Building {name}...")
            ok = _cmake_build(repo_dir, build_path, flags, log)
            if ok:
                log.success(f"  {name} ✓")
                built += 1
            else:
                log.warning(f"  {name} — build failed, continuing")

        log.info(f"Built {built}/{len(repos)} packages")

        # Collect libraries
        libs = _collect_libraries(build_path, repos)
        log.info(f"Libraries: {len(libs)} .a files")

        # Build rootfs
        log.step("Assembling rootfs...")
        rootfs = _build_rootfs(build_path, libs, "ebuild", log)
        log.success(f"Rootfs: {rootfs} ({sum(1 for _ in rootfs.rglob('*') if _.is_file())} files)")

        # Create initramfs
        log.step("Creating initramfs...")
        initramfs = _create_initramfs(rootfs, build_path)
        size_kb = initramfs.stat().st_size // 1024
        log.success(f"Initramfs: {initramfs} ({size_kb}KB)")

        log.success(f"Integration build complete — {built} packages built")

    @cli_group.command()
    @click.option("--workspace", default=None, type=click.Path(exists=True),
                  help="EoS workspace root (auto-detected if omitted).")
    @click.option("--build-dir", default="_integration_build", type=click.Path(),
                  help="Build output directory.")
    @click.option("--arch", default="x86_64",
                  type=click.Choice(list(QEMU_ARCHS.keys())),
                  help="QEMU target architecture.")
    @click.option("--timeout", default=60, type=int,
                  help="QEMU boot timeout in seconds.")
    @click.option("--kernel", "kernel_path", default=None, type=click.Path(exists=True),
                  help="Path to kernel image (auto-detected if omitted).")
    @click.option("--skip-build", is_flag=True,
                  help="Skip building — use existing build artifacts.")
    @click.pass_obj
    def qemu(log: Logger, workspace: Optional[str], build_dir: str,
             arch: str, timeout: int, kernel_path: Optional[str],
             skip_build: bool) -> None:
        """Build all packages and boot on QEMU for sanity testing.

        Combines the integration build with QEMU boot validation.
        Checks for "EoS booted successfully" and "TEST_PASSED=true" in
        the serial output.

        Examples:

            ebuild qemu

            ebuild qemu --arch aarch64

            ebuild qemu --arch x86_64 --timeout 120

            ebuild qemu --skip-build --kernel /boot/vmlinuz
        """
        log.header("ebuild — QEMU Sanity Test")

        build_path = Path(build_dir)

        # Step 1: Build (unless skipped)
        if not skip_build:
            ws = Path(workspace) if workspace else _find_workspace(Path.cwd())
            repos = _find_repos(ws)

            if not repos:
                log.error("No EoS repos found.")
                raise SystemExit(1)

            log.info(f"Workspace: {ws} ({len(repos)} repos)")
            build_path.mkdir(parents=True, exist_ok=True)

            built = 0
            for name, repo_dir in repos.items():
                cfg = REPOS.get(name, {})
                lang = cfg.get("lang", "c")

                if lang == "go":
                    sdk_sub = cfg.get("sdk_subdir")
                    if sdk_sub:
                        log.step(f"Building {name} C SDK...")
                        if _cmake_build(repo_dir, build_path, "", log, subdir=sdk_sub):
                            built += 1
                    continue

                log.step(f"Building {name}...")
                if _cmake_build(repo_dir, build_path, cfg.get("cmake_flag", ""), log):
                    built += 1

            libs = _collect_libraries(build_path, repos)
            log.info(f"Built {built} packages, {len(libs)} libraries")

            log.step("Assembling rootfs...")
            rootfs = _build_rootfs(build_path, libs, "ebuild-qemu", log)

            if os.name != "nt":
                log.step("Creating initramfs...")
                initramfs = _create_initramfs(rootfs, build_path)
            else:
                log.error("QEMU boot requires a Linux host kernel and QEMU.")
                raise SystemExit(1)
        else:
            initramfs = build_path / "initramfs.cpio.gz"
            if not initramfs.exists():
                log.error(f"No initramfs found at {initramfs}. Run without --skip-build first.")
                raise SystemExit(1)
            log.info("Using existing build artifacts")

        # Step 2: Find kernel
        if kernel_path:
            kernel = Path(kernel_path)
        else:
            kernel = _find_kernel(arch)
            if not kernel:
                log.error(f"No kernel found for {arch}. Use --kernel to specify one.")
                raise SystemExit(1)

        log.info(f"Kernel: {kernel}")
        log.info(f"Initramfs: {initramfs}")

        # Step 3: Boot QEMU
        output = _boot_qemu(arch, kernel, initramfs, timeout, log)

        # Step 4: Validate
        boot_log = build_path / f"boot-{arch}.log"
        boot_log.write_text("\n".join(output), encoding="utf-8")
        log.info(f"Boot log: {boot_log} ({len(output)} lines)")

        boot_ok = any("EoS booted successfully" in line for line in output)
        test_ok = any("TEST_PASSED=true" in line for line in output)
        panic = any("kernel panic" in line.lower() for line in output)

        log.header("Results")
        if boot_ok:
            log.success("EoS BOOT: passed")
        else:
            log.error("EoS BOOT: marker not found")

        if test_ok:
            log.success("TESTS: passed")
        else:
            log.warning("TESTS: marker not found")

        if panic:
            log.error("KERNEL PANIC detected")

        # Print last 15 lines
        if output:
            log.header("Boot Output (last 15 lines)")
            for line in output[-15:]:
                print(f"  {line}")

        if boot_ok and test_ok and not panic:
            log.success(f"\nQEMU sanity test PASSED ({arch})")
        else:
            log.error(f"\nQEMU sanity test FAILED ({arch})")
            raise SystemExit(1)


    @cli_group.command()
    @click.option("--target", default="x86_64", help="Target hardware (e.g., raspi4, stm32f4)")
    @click.option("--output", default="build", help="Output directory for SDK")
    @click.option("--list", "list_targets", is_flag=True, help="List all supported targets")
    @click.pass_obj
    def sdk(log: Logger, target: str, output: str, list_targets: bool) -> None:
        """Generate target-specific SDK (Yocto-style).

        Creates toolchain.cmake, environment-setup, sysroot, and
        eBoot board config for the specified hardware target.
        """
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from ebuild.sdk_generator import TARGET_ARCH, generate_sdk, list_targets as do_list

        if list_targets:
            do_list()
            return

        log.header("EoS SDK Generator")
        log.info("Target: " + target)
        log.info("Output: " + output)
        sdk_dir = generate_sdk(target, output)
        # Same gate as the pipeline path (commands.py step 4): a target outside
        # TARGET_ARCH is a deliberate fallback (host x86_64 compiler + FATAL_ERROR
        # eboot board), not a success. Exit non-zero instead of printing [ok].
        if target not in TARGET_ARCH:
            log.error("no cross-toolchain ships for " + target + "; the SDK fell back "
                      "to the host x86_64 compiler and eboot/eboot_board.cmake carries "
                      "a FATAL_ERROR. Run `ebuild sdk --list` for supported targets.")
            raise SystemExit(1)
        log.success("SDK generated: " + str(sdk_dir))

    # Named "package-deliverable", not "package": #77 added a `package`
    # command that writes an eFirmware .efw image, and register_commands()
    # runs last, so this one silently replaced it on the group and
    # tests/unit/test_package_efw.py got this signature instead. Two
    # different deliverables cannot share one name; the .efw image keeps
    # "package" because it is the step in the device flow.
    @cli_group.command("package-deliverable")
    @click.option("--target", required=True, help="Target hardware (e.g., raspi4)")
    @click.option("--version", default=__version__, help="Release version")
    @click.option("--build-dir", default="build", help="Build directory with compiled artifacts")
    @click.option("--output", default="dist", help="Output directory for deliverable")
    @click.option("--workspace", default=None, help="EoS workspace root (auto-detect)")
    @click.pass_obj
    def package(log: Logger, target: str, version: str, build_dir: str,
                output: str, workspace: Optional[str]) -> None:
        """Package deliverable ZIP for a hardware target.

        Bundles source code, SDK, cross-compiled libraries, eApps
        binaries, bootable image, and manifest into a single ZIP.
        """
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from ebuild.deliverable_packager import package_deliverable

        log.header("EoS Deliverable Packager")
        log.info("Target:  " + target)
        log.info("Version: " + version)
        zpath = package_deliverable(target, version, build_dir, output, workspace)
        log.success("Deliverable: " + str(zpath))

    @cli_group.command()
    @click.option("--target", default=None, help="Filter models by target hardware")
    @click.option("--tier", default=None, type=click.Choice(["micro","tiny","small","medium","large"]),
                  help="Filter by model tier")
    @click.option("--ram", default=None, type=int, help="Max RAM in MB — find best fitting model")
    @click.pass_obj
    def models(log: Logger, target: Optional[str], tier: Optional[str], ram: Optional[int]) -> None:
        """List available LLM models for EoS AI layer.

        Shows curated embedded-optimized models with RAM/storage
        requirements and recommended hardware for each tier.
        """
        log.header("EAI Model Registry")
        tier_map = {"micro": 0, "tiny": 1, "small": 2, "medium": 3, "large": 4}
        tier_names = ["micro (<100MB)", "tiny (100-500MB)", "small (500MB-2GB)",
                      "medium (2-4GB)", "large (4GB+)"]
        models_db = [
            ("tinyllama-1.1b-q2k",  "TinyLlama", 1100,  80,   60, 0, "STM32H7, ESP32-S3"),
            ("smollm-360m-q5",      "SmolLM",     360, 100,   75, 1, "RPi3, nRF5340"),
            ("qwen2-0.5b-q4",       "Qwen2",      500, 120,   90, 1, "RPi3, AM64x"),
            ("phi-1.5-q4",          "Phi",       1300, 200,  150, 1, "RPi3, BeagleBone"),
            ("qwen2-1.5b-q4",       "Qwen2",     1500, 500,  400, 2, "RPi4, SiFive"),
            ("phi-2-q4",            "Phi",       2700, 600,  500, 2, "RPi4, i.MX8M"),
            ("gemma-2b-q4",         "Gemma",     2000, 800,  650, 2, "RPi4, Jetson Nano"),
            ("phi-mini-q4",         "Phi",       3800,2048, 2300, 2, "RPi4 8GB (DEFAULT)"),
            ("llama-3.2-3b-q4",     "Llama",     3000,2500, 2000, 3, "RPi5, Jetson Nano"),
            ("mistral-7b-q3k",      "Mistral",   7000,3500, 3000, 3, "Jetson Nano, x86"),
            ("llama-3.2-8b-q4",     "Llama",     8000,6000, 5000, 4, "x86 edge, Orin"),
            ("qwen2.5-7b-q4",       "Qwen2.5",   7000,5500, 4500, 4, "x86 edge, Orin"),
        ]
        print("")
        print("  %-25s %-8s %6s %6s %7s %-16s %s" % (
            "Model", "Family", "Params", "RAM", "Storage", "Tier", "Hardware"))
        print("  " + "-"*25 + " " + "-"*8 + " " + "-"*6 + " " + "-"*6 + " " +
              "-"*7 + " " + "-"*16 + " " + "-"*25)
        for name, family, params, r, s, t, hw in models_db:
            if tier and t != tier_map.get(tier, -1):
                continue
            if ram and r > ram:
                continue
            print("  %-25s %-8s %5dM %4dMB %5dMB %-16s %s" % (
                name, family, params, r, s, tier_names[t], hw))

        if ram:
            # Find best fit
            best = None
            for name, family, params, r, s, t, hw in models_db:
                if r <= ram:
                    if not best or params > best[2]:
                        best = (name, family, params, r, s, t, hw)
            if best:
                print("")
                log.success("Best fit for %dMB RAM: %s (%dM params, %dMB RAM)" % (
                    ram, best[0], best[2], best[3]))
