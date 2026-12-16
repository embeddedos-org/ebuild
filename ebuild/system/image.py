# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""OS image builder module.

Handles disk image creation (raw, qcow2, tar) for embedded Linux systems.
Cross-platform: uses Python stdlib where possible, shell tools as fallback.
"""

from __future__ import annotations

import functools
import os
import subprocess
import sys
import posixpath
import tarfile
from pathlib import Path
from typing import Optional

from ebuild.cli.logger import Logger

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"


#: Directories in a Linux rootfs whose contents must be executable. A rootfs
#: assembled on Windows has no POSIX mode for the archive to copy, so an image
#: built there shipped /etc/init.d/rcS as 0644 and BusyBox could not run
#: ``::sysinit:/etc/init.d/rcS`` -- the target did not boot.
_TARGET_EXEC_DIRS = frozenset({
    "bin", "sbin", "usr/bin", "usr/sbin", "usr/local/bin", "usr/local/sbin",
    "etc/init.d", "etc/rc.d", "etc/network/if-up.d", "etc/network/if-down.d",
})

#: Files in a Linux rootfs only root may read: they hold password hashes.
#: Synthesising 0644 for them on Windows shipped /etc/shadow world-readable.
_TARGET_PRIVATE_FILES = frozenset({"etc/shadow", "etc/gshadow"})


def _private_archive_paths(rootfs_dir: Path) -> frozenset[str]:
    """Archive-relative paths that must not be world-readable.

    _TARGET_PRIVATE_FILES names the hash files by the path the target reads
    them from. Any symlink on that path puts the bytes in a different member,
    and that member is the one whose mode decides who can read them: tar does
    not apply a symlink's own mode on extraction, so protecting the link
    protects nothing. Resolving once per archive keeps _target_member a pure
    function of one member.

    Every private path is resolved, not only the ones that are themselves
    symlinks: a symlinked *parent* moves the bytes just as surely as a
    symlinked leaf. With ``etc -> config`` and a regular ``config/shadow``,
    ``(root / "etc/shadow").is_symlink()`` is false and the hashes are in
    ``./config/shadow``. Resolving a path that holds no symlink is harmless:
    it yields that path, which is in the set already.

    A hard link is another name for the same bytes, and tar stores them under
    whichever name it meets first. Every name of a private file is private.

    A path that dangles, loops, or leaves the rootfs adds nothing: no member
    of this archive holds the hashes.
    """
    private = set(_TARGET_PRIVATE_FILES)
    root = Path(rootfs_dir).resolve()
    for relative in _TARGET_PRIVATE_FILES:
        try:
            target = (root / relative).resolve(strict=True).relative_to(root)
        except (OSError, RuntimeError, ValueError):
            continue
        private.add(target.as_posix())
        private.update(_hard_link_names(root, root / target))
    return frozenset(private)


def _hard_link_names(root: Path, path: Path) -> set[str]:
    """Archive-relative names of every file under *root* sharing *path*'s bytes."""
    wanted = os.lstat(path)
    if wanted.st_nlink < 2:
        return set()
    names = set()
    for directory, _, files in os.walk(root):
        for name in files:
            candidate = os.path.join(directory, name)
            if os.path.samestat(os.lstat(candidate), wanted):
                names.add(Path(candidate).relative_to(root).as_posix())
    return names


def _target_member(
    member: tarfile.TarInfo,
    private_files: frozenset[str] = _TARGET_PRIVATE_FILES,
) -> tarfile.TarInfo:
    """Normalise one archive member for the Linux target.

    The build host's owner and group describe the host, not the target, so
    every member is owned by root.

    The mode is synthesised from the target layout only on Windows, which has
    no POSIX mode to copy. A POSIX host's mode is the one the rootfs was
    built with, and is preserved exactly: replacing it stripped the execute
    bit from executables outside the listed directories (an SDK tool under
    /opt, a /init), the setuid and sticky bits, and the privacy of /etc/shadow.

    Preserving the mode is only safe because RootfsBuilder now sets an
    explicit mode on everything it creates (see rootfs.set_target_mode), so
    what is preserved describes the target rather than the build host's
    umask. Nothing is added here on POSIX: a file's mode in the image is the
    mode it has in the rootfs.
    """
    member.uid = member.gid = 0
    member.uname = member.gname = "root"
    if member.issym():
        return member
    if not IS_WINDOWS:
        return member
    # A hard-link member is not skipped: extracting one can apply its mode to
    # the bytes it shares (Python's tarfile does), and Windows reports 0666.
    if member.isdir():
        member.mode = 0o755
        return member
    # arcname is ".", so names arrive as "./etc/init.d/rcS". Strip exactly
    # that prefix: lstrip("./") strips *characters*, so "./.bin/data"
    # became "bin/data" and a hidden directory matched the exec list.
    name = member.name[2:] if member.name.startswith("./") else member.name
    if name in private_files:
        member.mode = 0o600
        return member
    parent = posixpath.dirname(name)
    member.mode = 0o755 if parent in _TARGET_EXEC_DIRS else 0o644
    return member


class ImageError(Exception):
    """Raised when image creation fails."""


def _has_command(name: str) -> bool:
    """Check if a shell command is available on this platform."""
    try:
        subprocess.run(
            ["where" if IS_WINDOWS else "which", name],
            capture_output=True, check=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


class ImageBuilder:
    """Creates bootable disk images from assembled rootfs and kernel."""

    SUPPORTED_FORMATS = ("raw", "qcow2", "tar", "ext4", "squashfs")

    def __init__(self, build_dir: Path, log: Optional[Logger] = None) -> None:
        self.build_dir = build_dir
        self.output_dir = build_dir / "images"
        self.log = log

    def create(
        self,
        rootfs_dir: Path,
        kernel_image: Optional[Path] = None,
        image_format: str = "raw",
        image_size_mb: int = 256,
        label: str = "eos-rootfs",
    ) -> Path:
        """Create a disk image from a rootfs directory.

        Args:
            rootfs_dir: Path to the assembled root filesystem.
            kernel_image: Optional kernel image to include.
            image_format: Output format (raw, qcow2, tar, ext4, squashfs).
            image_size_mb: Image size in megabytes (for raw/ext4).
            label: Filesystem label.

        Returns:
            Path to the created image file.
        """
        if image_format not in self.SUPPORTED_FORMATS:
            raise ImageError(
                f"Unsupported format '{image_format}'. "
                f"Supported: {', '.join(self.SUPPORTED_FORMATS)}"
            )

        self.output_dir.mkdir(parents=True, exist_ok=True)

        if image_format == "tar":
            return self._create_tar(rootfs_dir, label)
        elif image_format == "raw":
            return self._create_raw(rootfs_dir, kernel_image, image_size_mb, label)
        elif image_format == "qcow2":
            return self._create_qcow2(rootfs_dir, kernel_image, image_size_mb, label)
        elif image_format == "ext4":
            return self._create_ext4(rootfs_dir, image_size_mb, label)
        elif image_format == "squashfs":
            return self._create_squashfs(rootfs_dir, label)
        else:
            raise ImageError(f"Format '{image_format}' not implemented")

    def _create_tar(self, rootfs_dir: Path, label: str) -> Path:
        """Create tar.gz archive using Python tarfile (cross-platform).

        Members are normalised for the target rather than copied from the
        build host: see _target_member.
        """
        output = self.output_dir / f"{label}.tar.gz"
        if self.log:
            self.log.step(f"Creating tar image: {output}")

        member_filter = functools.partial(
            _target_member, private_files=_private_archive_paths(rootfs_dir)
        )
        with tarfile.open(str(output), "w:gz") as tar:
            tar.add(str(rootfs_dir), arcname=".", filter=member_filter)

        return output

    def _create_empty_image(self, output: Path, size_mb: int) -> None:
        """Create an empty image file (cross-platform)."""
        if IS_WINDOWS:
            # Use fsutil on Windows, or Python fallback
            try:
                size_bytes = size_mb * 1024 * 1024
                subprocess.run(
                    ["fsutil", "file", "createnew", str(output), str(size_bytes)],
                    capture_output=True, check=True,
                )
            except (subprocess.CalledProcessError, FileNotFoundError):
                # Python fallback — works everywhere
                with open(str(output), "wb") as f:
                    f.seek(size_mb * 1024 * 1024 - 1)
                    f.write(b"\0")
        else:
            # Unix: try dd, fall back to Python
            try:
                subprocess.run(
                    ["dd", "if=/dev/zero", f"of={output}",
                     "bs=1M", f"count={size_mb}"],
                    capture_output=True, check=True,
                )
            except (subprocess.CalledProcessError, FileNotFoundError):
                with open(str(output), "wb") as f:
                    f.seek(size_mb * 1024 * 1024 - 1)
                    f.write(b"\0")

    def _create_raw(
        self,
        rootfs_dir: Path,
        kernel_image: Optional[Path],
        size_mb: int,
        label: str,
    ) -> Path:
        output = self.output_dir / f"{label}.img"
        if self.log:
            self.log.step(f"Creating raw image: {output} ({size_mb}MB)")

        self._create_empty_image(output, size_mb)
        return output

    def _create_qcow2(
        self,
        rootfs_dir: Path,
        kernel_image: Optional[Path],
        size_mb: int,
        label: str,
    ) -> Path:
        output = self.output_dir / f"{label}.qcow2"
        if self.log:
            self.log.step(f"Creating qcow2 image: {output}")

        if not _has_command("qemu-img"):
            raise ImageError(
                "qemu-img not found. Install QEMU tools:\n"
                "  Linux:   sudo apt install qemu-utils\n"
                "  macOS:   brew install qemu\n"
                "  Windows: choco install qemu"
            )

        cmd = ["qemu-img", "create", "-f", "qcow2", str(output), f"{size_mb}M"]
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode != 0:
            raise ImageError(
                f"qemu-img failed: {result.stderr.decode(errors='replace').strip()}"
            )

        return output

    def _create_ext4(self, rootfs_dir: Path, size_mb: int, label: str) -> Path:
        output = self.output_dir / f"{label}.ext4"
        if self.log:
            self.log.step(f"Creating ext4 image: {output}")

        if IS_WINDOWS:
            raise ImageError(
                "ext4 image creation is not supported on Windows.\n"
                "Use WSL or a Linux VM, or choose 'tar' or 'raw' format instead."
            )

        self._create_empty_image(output, size_mb)

        if _has_command("mkfs.ext4"):
            result = subprocess.run(
                ["mkfs.ext4", "-L", label, "-d", str(rootfs_dir), str(output)],
                capture_output=True,
            )
            if result.returncode != 0:
                # What is on disk is still the zero-filled file, not an
                # ext4 image; do not leave it where it looks like one.
                output.unlink(missing_ok=True)
                raise ImageError(
                    f"mkfs.ext4 failed: {result.stderr.decode(errors='replace').strip()}"
                )
        else:
            raise ImageError(
                "mkfs.ext4 not found. Install e2fsprogs:\n"
                "  Linux: sudo apt install e2fsprogs\n"
                "  macOS: brew install e2fsprogs"
            )

        return output

    def _create_squashfs(self, rootfs_dir: Path, label: str) -> Path:
        output = self.output_dir / f"{label}.squashfs"
        if self.log:
            self.log.step(f"Creating squashfs image: {output}")

        if IS_WINDOWS:
            raise ImageError(
                "SquashFS image creation is not supported on Windows.\n"
                "Use WSL or a Linux VM, or choose 'tar' format instead."
            )

        if not _has_command("mksquashfs"):
            raise ImageError(
                "mksquashfs not found. Install squashfs-tools:\n"
                "  Linux: sudo apt install squashfs-tools\n"
                "  macOS: brew install squashfs"
            )

        cmd = ["mksquashfs", str(rootfs_dir), str(output),
               "-noappend", "-comp", "zstd"]
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode != 0:
            raise ImageError(
                f"mksquashfs failed: {result.stderr.decode(errors='replace').strip()}"
            )

        return output
