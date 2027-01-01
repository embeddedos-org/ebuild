# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Root filesystem assembly.

Creates a Linux-compatible root filesystem with FHS skeleton,
init system configuration, and user setup.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional


class RootfsError(Exception):
    """Raised when rootfs assembly fails."""


#: Mode for a rootfs file every user must be able to read (passwd, hosts,
#: inittab...). The image's modes describe the target, so they must not
#: depend on the build host's umask.
TARGET_FILE_MODE = 0o644
#: Mode for a rootfs directory: traversable and readable by everyone.
TARGET_DIR_MODE = 0o755
#: Mode for a file only root may read. /etc/shadow holds password hashes.
TARGET_PRIVATE_MODE = 0o600
#: Mode for an executable (rcS, and anything under bin/ or sbin/).
TARGET_EXEC_MODE = 0o755


def set_target_mode(path: Path, mode: int) -> None:
    """Give *path* an explicit target mode, where the host has modes.

    What a rootfs file's permissions should be is a property of the image,
    not of whoever built it. Left to ``open()`` and ``mkdir()`` the mode is
    the host umask: under the usual 022 that happens to look right, but
    under 077 the image ships /etc at 0700 and nothing but root can read a
    config file or traverse a directory. Windows has no POSIX mode to set;
    there the archive writer synthesises one from the target layout.
    """
    if os.name != "nt":
        path.chmod(mode)


def write_target_text(path: Path, content: str, mode: int = TARGET_FILE_MODE) -> None:
    """Write a text file for the Linux target, whatever the build host.

    ``Path.write_text`` translates ``\\n`` to the host separator, so on
    Windows rcS got a ``#!/bin/sh\\r`` shebang and every passwd entry a
    ``/bin/sh\\r`` shell. ``write_text(newline=...)`` needs Python 3.10;
    this package supports 3.8, hence ``open``. UTF-8 rather than the host
    locale for the same reason: the reader is the target, not the host.

    *mode* is applied explicitly for the same reason, so the image does
    not inherit the build host's umask.
    """
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    set_target_mode(path, mode)


FHS_DIRS = [
    "bin", "sbin", "usr/bin", "usr/sbin", "usr/lib",
    "etc", "etc/init.d", "etc/network",
    "var/log", "var/run", "var/tmp",
    "tmp", "dev", "proc", "sys", "run",
    "home", "root", "opt", "mnt", "media",
    "lib", "lib/modules", "lib/firmware",
    "boot",
]


# Shadow password field for a locked account: no password can log in.
LOCKED_PASSWORD = "!"

# Characters that must never appear in a passwd/shadow field: the field
# separator, line breaks, and control characters (including NUL and DEL).
_FORBIDDEN_FIELD_CHARS = frozenset(":\n\r") | frozenset(
    chr(c) for c in range(0x20)
) | frozenset("\x7f")


def _validate_passwd_field(value: str, label: str) -> str:
    """Reject a value that would break /etc/passwd or /etc/shadow lines.

    A ``:`` or newline smuggled into a name, shell, or home would inject
    extra fields or whole lines into the account files, so anything
    containing one (or any control character) is refused outright.
    """
    if not isinstance(value, str):
        raise RootfsError(
            f"{label} must be a string, got {type(value).__name__}"
        )
    if value == "":
        raise RootfsError(f"{label} must not be empty")
    bad = sorted(set(value) & _FORBIDDEN_FIELD_CHARS)
    if bad:
        raise RootfsError(
            f"{label} contains forbidden character(s): {bad!r}"
        )
    return value


def _validate_username(name: str) -> str:
    """Validate a login name for use in passwd/shadow/group lines."""
    name = _validate_passwd_field(name, "user name")
    if name == "root":
        raise RootfsError("user name 'root' is reserved for UID 0")
    if name in (".", "..") or name.startswith("-"):
        raise RootfsError(f"invalid user name: {name!r}")
    if any(c in name for c in "/ \t"):
        raise RootfsError(
            f"user name {name!r} must not contain '/' or whitespace"
        )
    return name


def _validate_absolute_path(value: str, label: str) -> str:
    """Validate a shell or home path for use in a passwd line."""
    value = _validate_passwd_field(value, label)
    if not value.startswith("/"):
        raise RootfsError(f"{label} must be an absolute path: {value!r}")
    parts = [part for part in value.split("/") if part not in ("", ".")]
    if ".." in parts:
        raise RootfsError(f"{label} must not contain '..': {value!r}")
    return value


def _validate_password_hash(password_hash: str) -> str:
    """Validate a crypt(3) password hash for /etc/shadow.

    Accepts only the ``$id$salt$hash`` form. The lock markers ``!`` and
    ``*`` are not hashes and are refused here, so a caller cannot
    accidentally pass a lock value where a usable password was meant.
    """
    value = _validate_passwd_field(password_hash, "password hash")
    if not value.startswith("$") or value.count("$") < 2:
        raise RootfsError(
            "password hash must be a crypt(3) hash such as "
            "'$6$salt$hash'"
        )
    return value


class RootfsBuilder:
    """Assembles a root filesystem from packages and configuration."""

    def __init__(self, build_dir: Path) -> None:
        self.build_dir = build_dir
        self.rootfs_dir = build_dir / "rootfs"

    def create_skeleton(self) -> Path:
        """Create the FHS directory skeleton."""
        for d in FHS_DIRS:
            directory = self.rootfs_dir / d
            directory.mkdir(parents=True, exist_ok=True)
            set_target_mode(directory, TARGET_DIR_MODE)
        set_target_mode(self.rootfs_dir, TARGET_DIR_MODE)

        # Create essential device nodes (as regular files for non-root)
        (self.rootfs_dir / "dev" / ".keep").touch()

        return self.rootfs_dir

    def install_init(self, init_system: str = "busybox") -> None:
        """Install the init system configuration."""
        inittab = self.rootfs_dir / "etc" / "inittab"

        if init_system == "busybox":
            write_target_text(
                inittab,
                "::sysinit:/etc/init.d/rcS\n"
                "::respawn:/sbin/getty -L 115200 ttyS0 vt100\n"
                "::ctrlaltdel:/sbin/reboot\n"
                "::shutdown:/bin/umount -a -r\n"
            )
        elif init_system == "systemd":
            (self.rootfs_dir / "etc" / "systemd").mkdir(parents=True, exist_ok=True)

        # Create rcS init script
        rcs = self.rootfs_dir / "etc" / "init.d" / "rcS"
        write_target_text(
            rcs,
            "#!/bin/sh\n"
            "mount -t proc proc /proc\n"
            "mount -t sysfs sysfs /sys\n"
            "mount -t devtmpfs devtmpfs /dev\n"
            # configure_network() writes the assembled hostname here; "eos"
            # only if it is absent (install_init() used on its own). A failed
            # load of a present /etc/hostname stays an error rather than
            # silently booting under the wrong name (QUALITY.md: never fail
            # silently).
            "if [ -s /etc/hostname ]; then\n"
            "  hostname -F /etc/hostname\n"
            "else\n"
            "  hostname eos\n"
            "fi\n"
            "echo 'EoS booted successfully'\n"
        )
        set_target_mode(rcs, TARGET_EXEC_MODE)

    def _write_account_file(self, name: str, content: str) -> None:
        """Write one /etc account file (passwd, group, or shadow).

        The only credential material ever written here is a validated
        crypt(3) hash or a "!" lock marker (see _validate_password_hash);
        /etc/shadow is the designated store for password hashes, so this
        is not clear-text storage of a password.
        """
        path = self.rootfs_dir / "etc" / name
        # /etc/shadow is the only one of these that must not be world
        # readable: it holds the password hashes. passwd and group are
        # read by every process that resolves a uid or gid.
        mode = TARGET_PRIVATE_MODE if name == "shadow" else TARGET_FILE_MODE
        # Writes only validated crypt(3) hashes or "!" lock markers to
        # /etc/shadow (the designated hash store), never a clear-text
        # password - the CodeQL clear-text-storage alert is a false
        # positive here, suppressed with the justification below.
        write_target_text(path, content, mode)  # codeql[py/clear-text-storage-sensitive-data]

    def configure_users(
        self,
        users: Optional[List[Dict[str, Any]]] = None,
        root_password_hash: Optional[str] = None,
        allow_passwordless_root: bool = False,
    ) -> None:
        """Create /etc/passwd, /etc/group, /etc/shadow.

        Accounts are locked by default: root and every user get ``!`` in
        the shadow password field, so no password can log in. A usable
        password comes only from an explicit ``password_hash`` (a crypt(3)
        hash) on that account, or from the explicit opt-in
        ``allow_passwordless=True`` on a user dict /
        ``allow_passwordless_root=True`` for root. Passwordless accounts
        are never the default.

        Every name, shell, home, and hash is validated before anything is
        written, so a ``:``, newline, or control character can never
        inject extra fields or lines into the account files.
        """
        if root_password_hash is not None and allow_passwordless_root:
            raise RootfsError(
                "root_password_hash and allow_passwordless_root are "
                "mutually exclusive"
            )
        if root_password_hash is not None:
            root_shadow_pw = _validate_password_hash(root_password_hash)
        elif allow_passwordless_root:
            root_shadow_pw = ""
        else:
            root_shadow_pw = LOCKED_PASSWORD

        passwd_lines = ["root:x:0:0:root:/root:/bin/sh\n"]
        group_lines = ["root:x:0:\n"]
        shadow_lines = [f"root:{root_shadow_pw}:0:0:99999:7:::\n"]

        home_dirs: List[Path] = []
        seen_names = {"root"}
        if users:
            uid = 1000
            for user in users:
                name = _validate_username(user.get("name", "user"))
                if name in seen_names:
                    raise RootfsError(f"duplicate user name: {name!r}")
                seen_names.add(name)
                shell = _validate_absolute_path(
                    user.get("shell", "/bin/sh"), "shell"
                )
                home = _validate_absolute_path(
                    user.get("home", f"/home/{name}"), "home"
                )
                password_hash = user.get("password_hash")
                allow_passwordless = user.get("allow_passwordless", False)
                if password_hash is not None and allow_passwordless:
                    raise RootfsError(
                        f"user {name!r}: password_hash and "
                        "allow_passwordless are mutually exclusive"
                    )
                if password_hash is not None:
                    shadow_pw = _validate_password_hash(password_hash)
                elif allow_passwordless:
                    shadow_pw = ""
                else:
                    shadow_pw = LOCKED_PASSWORD
                passwd_lines.append(
                    f"{name}:x:{uid}:{uid}:{name}:{home}:{shell}\n"
                )
                group_lines.append(f"{name}:x:{uid}:\n")
                shadow_lines.append(
                    f"{name}:{shadow_pw}:0:0:99999:7:::\n"
                )
                safe_home = os.path.normpath(home.lstrip("/"))
                home_dirs.append(self.rootfs_dir / safe_home)
                uid += 1

        # All validation passed; only now touch the filesystem, so a bad
        # account can never leave a half-written passwd/shadow behind.
        self._write_account_file("passwd", "".join(passwd_lines))
        self._write_account_file("group", "".join(group_lines))
        self._write_account_file("shadow", "".join(shadow_lines))
        for home_dir in home_dirs:
            home_dir.mkdir(parents=True, exist_ok=True)

    def configure_network(self, hostname: str = "eos") -> None:
        """Create basic network configuration."""
        write_target_text(self.rootfs_dir / "etc" / "hostname", f"{hostname}\n")
        write_target_text(
            self.rootfs_dir / "etc" / "hosts",
            f"127.0.0.1\tlocalhost\n"
            f"127.0.1.1\t{hostname}\n"
        )
        write_target_text(
            self.rootfs_dir / "etc" / "resolv.conf", "nameserver 8.8.8.8\n"
        )

    def install_packages(self, package_dirs: List[Path]) -> None:
        """Install built packages into the rootfs."""
        for pkg_dir in package_dirs:
            if not pkg_dir.exists():
                continue
            # Copy package contents into rootfs
            for item in pkg_dir.rglob("*"):
                if item.is_file():
                    rel = item.relative_to(pkg_dir)
                    dest = self.rootfs_dir / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    self._install_file(item, dest)

    @staticmethod
    def _install_file(source: Path, dest: Path) -> None:
        """Copy *source* to *dest* with its mode, replacing an earlier install.

        The copy is made beside *dest* and then moved over it: an installed
        file may be read-only, and it must stay if the copy fails. A directory
        at *dest* is an error.
        """
        fd, name = tempfile.mkstemp(prefix=".install-", dir=str(dest.parent))
        os.close(fd)
        try:
            shutil.copyfile(source, name)
            # Programs must stay executable. Windows has no such bit, and there
            # the image writer sets one from the target layout. Its read-only
            # flag must not be copied: it would block the next install.
            if os.name != "nt":
                shutil.copymode(source, name)
            os.replace(name, dest)
        except BaseException:
            os.unlink(name)
            raise

    def assemble(
        self,
        init_system: str = "busybox",
        hostname: str = "eos",
        users: Optional[List[Dict[str, Any]]] = None,
        root_password_hash: Optional[str] = None,
        allow_passwordless_root: bool = False,
    ) -> Path:
        """Full rootfs assembly pipeline."""
        self.create_skeleton()
        self.install_init(init_system)
        self.configure_users(
            users,
            root_password_hash=root_password_hash,
            allow_passwordless_root=allow_passwordless_root,
        )
        self.configure_network(hostname)
        return self.rootfs_dir
