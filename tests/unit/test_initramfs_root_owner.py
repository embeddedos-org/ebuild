"""Every record in the initramfs `ebuild integration` writes is owned by root.

The newc writer used to copy the build host's uid and gid into each record.
On a Linux host whose builder has uid 1000 -- the first user on most
distributions -- that made every file in the guest, /etc/shadow and
/etc/passwd included, belong to uid 1000, which RootfsBuilder also gives to
the guest's first account ("eos"). That account could then rewrite the
password files and become root.
"""
import gzip
import os
from pathlib import Path

from ebuild.cli import integration
from ebuild.cli.integration import _create_initramfs

HOST_UID = 1000
HOST_GID = 1000


def _owners(data: bytes):
    """(name, uid, gid) of each newc record, trailer excluded."""
    owners = []
    offset = 0
    while True:
        header = data[offset:offset + 110]
        assert header[:6] == b"070701"
        fields = [int(header[i:i + 8], 16) for i in range(6, 110, 8)]
        uid, gid, file_size, name_size = fields[2], fields[3], fields[6], fields[11]
        offset += 110
        name = os.fsdecode(data[offset:offset + name_size - 1])
        offset += name_size
        offset += -offset % 4
        offset += file_size
        offset += -offset % 4
        if name == "TRAILER!!!":
            return owners
        owners.append((name, uid, gid))


def test_records_are_owned_by_root_not_the_build_user(tmp_path: Path, monkeypatch) -> None:
    rootfs = tmp_path / "rootfs"
    (rootfs / "etc").mkdir(parents=True)
    (rootfs / "etc" / "shadow").write_text("root:!:1::::::\n", encoding="utf-8")
    (rootfs / "etc" / "passwd").write_text("root:x:0:0::/root:/bin/sh\n", encoding="utf-8")

    real_lstat = Path.lstat

    def lstat_as_build_user(path):
        # The host's metadata as an unprivileged Linux builder sees it. On
        # Windows os.stat reports uid 0, which would hide the defect.
        st = real_lstat(path)
        return os.stat_result((
            st.st_mode, st.st_ino, st.st_dev, st.st_nlink, HOST_UID, HOST_GID,
            st.st_size, int(st.st_atime), int(st.st_mtime), int(st.st_ctime),
        ))

    monkeypatch.setattr(integration.Path, "lstat", lstat_as_build_user)
    initramfs = _create_initramfs(rootfs, tmp_path)
    monkeypatch.undo()

    owners = _owners(gzip.decompress(initramfs.read_bytes()))
    names = {name for name, _, _ in owners}
    assert {".", "./etc", "./etc/shadow", "./etc/passwd"} <= names
    not_root = [(name, uid, gid) for name, uid, gid in owners if (uid, gid) != (0, 0)]
    assert not not_root, f"records not owned by root:root: {not_root}"
