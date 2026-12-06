# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Regression tests for security, correctness, and consistency loopholes."""

from __future__ import annotations

import hashlib
import io
import os
import stat
import subprocess
import tarfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from click.testing import CliRunner

from ebuild.build import firmware_image, footprint
from ebuild.build.ninja_backend import NinjaBackend
from ebuild.build.toolchain import ResolvedToolchain
from ebuild.cli import commands
from ebuild.cli.commands import cli
from ebuild.core.config import ProjectConfig, TargetConfig, ToolchainConfig
from ebuild.packages.fetcher import FetchError, PackageFetcher
from ebuild.packages.profiles import ProfileError, get_profile, resolve_profile
from ebuild.packages.recipe import PackageRecipe, RecipeError, load_recipe_from_string
from ebuild.system import doctor
from ebuild.system.image import ImageBuilder, ImageError
from ebuild.system.rootfs import RootfsBuilder, RootfsError


def _make_targz(member_name: str = "pkg/hello.txt", data: bytes = b"hello") -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        info = tarfile.TarInfo(member_name)
        info.size = len(data)
        info.mtime = 0
        tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class TestRecipeHardening:
    def test_to_dict_round_trip_preserves_install_args(self):
        recipe = PackageRecipe(
            name="demo",
            version="1.2.3",
            url="https://example.com/demo-1.2.3.tar.gz",
            checksum="sha256:" + "a" * 64,
            build_system="cmake",
            dependencies=["zlib"],
            configure_args=["-DFOO=ON"],
            build_args=["VERBOSE=1"],
            install_args=["--strip"],
            patches=["fix.patch"],
            description="Demo package",
            license="MIT",
        )
        dumped = yaml.safe_dump(recipe.to_dict(), sort_keys=False)
        parsed = load_recipe_from_string(dumped)
        assert parsed == recipe

    @pytest.mark.parametrize("bad_name", ["../evil", "a/b", r"a\b", "C:evil", "."])
    def test_rejects_path_traversal_in_name(self, bad_name):
        recipe = PackageRecipe(
            name=bad_name,
            version="1.0.0",
            url="https://example.com/demo.tar.gz",
        )
        with pytest.raises(RecipeError, match="invalid name"):
            recipe.validate()

    @pytest.mark.parametrize("bad_ver", ["../../1.0", "1.0/2", r"1.0\2", "1.0:2", ".."])
    def test_rejects_path_traversal_in_version(self, bad_ver):
        recipe = PackageRecipe(
            name="demo",
            version=bad_ver,
            url="https://example.com/demo.tar.gz",
        )
        with pytest.raises(RecipeError, match="invalid version"):
            recipe.validate()

    def test_null_version_in_yaml_does_not_become_literal_none_string(self):
        content = """
package: demo
version: null
url: https://example.com/demo.tar.gz
"""
        with pytest.raises(RecipeError, match="version"):
            load_recipe_from_string(content)


class TestFetcherHardening:
    def test_uppercase_sha256_checksum_is_accepted(self, tmp_path, monkeypatch):
        payload = _make_targz()
        digest = hashlib.sha256(payload).hexdigest().upper()

        monkeypatch.setattr(
            "ebuild.packages.fetcher.urlretrieve",
            lambda _url, fn: Path(fn).write_bytes(payload),
        )
        fetcher = PackageFetcher(tmp_path / "dl")
        recipe = PackageRecipe(
            name="demo",
            version="1.0.0",
            url="https://example.com/demo-1.0.0.tar.gz",
            checksum=f"SHA256:{digest}",
        )
        out = fetcher.fetch(recipe, tmp_path / "src")
        assert (out / "pkg" / "hello.txt").read_bytes() == b"hello"

    def test_url_with_query_string_and_fragment_extracts_cleanly(self, tmp_path, monkeypatch):
        payload = _make_targz()
        digest = hashlib.sha256(payload).hexdigest()

        monkeypatch.setattr(
            "ebuild.packages.fetcher.urlretrieve",
            lambda _url, fn: Path(fn).write_bytes(payload),
        )
        fetcher = PackageFetcher(tmp_path / "dl")
        recipe = PackageRecipe(
            name="demo",
            version="1.0.0",
            url="https://example.com/demo-1.0.0.tar.gz?token=secret#top",
            checksum=f"sha256:{digest}",
        )
        out = fetcher.fetch(recipe, tmp_path / "src")
        assert (out / "pkg" / "hello.txt").is_file()
        assert (tmp_path / "dl" / "demo-1.0.0" / "demo-1.0.0.tar.gz").is_file()

    def test_unsafe_slug_is_refused_in_archive_path(self, tmp_path):
        fetcher = PackageFetcher(tmp_path / "dl")
        recipe = PackageRecipe(
            name="../../escape",
            version="1.0.0",
            url="https://example.com/demo.tar.gz",
            checksum="sha256:" + "a" * 64,
        )
        with pytest.raises(FetchError, match="Unsafe"):
            fetcher.fetch(recipe, tmp_path / "src")

    @pytest.mark.parametrize(
        "bad_member",
        [r"..\..\evil.txt", "C:evil.txt", "../outside.txt"],
    )
    def test_zip_traversal_variants_rejected(self, tmp_path, monkeypatch, bad_member):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(bad_member, b"owned")
        raw = buf.getvalue()
        digest = hashlib.sha256(raw).hexdigest()

        monkeypatch.setattr(
            "ebuild.packages.fetcher.urlretrieve",
            lambda _url, fn: Path(fn).write_bytes(raw),
        )
        fetcher = PackageFetcher(tmp_path / "dl")
        recipe = PackageRecipe(
            name="demo",
            version="1.0.0",
            url="https://example.com/demo.zip",
            checksum=f"sha256:{digest}",
        )
        with pytest.raises(FetchError, match="Zip path traversal"):
            fetcher.fetch(recipe, tmp_path / "src")

    def test_zip_symlink_is_rejected(self, tmp_path, monkeypatch):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            info = zipfile.ZipInfo("evil_link")
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(info, "/etc/passwd")
        raw = buf.getvalue()
        digest = hashlib.sha256(raw).hexdigest()

        monkeypatch.setattr(
            "ebuild.packages.fetcher.urlretrieve",
            lambda _url, fn: Path(fn).write_bytes(raw),
        )
        fetcher = PackageFetcher(tmp_path / "dl")
        recipe = PackageRecipe(
            name="demo",
            version="1.0.0",
            url="https://example.com/demo.zip",
            checksum=f"sha256:{digest}",
        )
        with pytest.raises(FetchError, match="Zip symlink rejected"):
            fetcher.fetch(recipe, tmp_path / "src")

    def test_tar_fallback_rejects_outside_hardlink(self, tmp_path, monkeypatch):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            info = tarfile.TarInfo("sub/link")
            info.type = tarfile.LNKTYPE
            info.linkname = "../../outside"
            tf.addfile(info)
        raw = buf.getvalue()
        digest = hashlib.sha256(raw).hexdigest()

        monkeypatch.setattr(
            "ebuild.packages.fetcher.urlretrieve",
            lambda _url, fn: Path(fn).write_bytes(raw),
        )
        monkeypatch.delattr(tarfile, "data_filter", raising=False)
        fetcher = PackageFetcher(tmp_path / "dl")
        recipe = PackageRecipe(
            name="demo",
            version="1.0.0",
            url="https://example.com/demo.tar.gz",
            checksum=f"sha256:{digest}",
        )
        with pytest.raises(FetchError, match="Tar link path traversal"):
            fetcher.fetch(recipe, tmp_path / "src")


class TestProfilesHardening:
    def test_get_profile_rejects_path_traversal(self, tmp_path):
        with pytest.raises(ProfileError, match="Invalid profile name"):
            get_profile("../secret", custom_dirs=[tmp_path])

    def test_resolve_profile_detects_inheritance_cycle(self, tmp_path):
        (tmp_path / "a.yaml").write_text("name: a\nextends: b\n", encoding="utf-8")
        (tmp_path / "b.yaml").write_text("name: b\nextends: a\n", encoding="utf-8")
        with pytest.raises(ProfileError, match="Circular profile inheritance"):
            resolve_profile("a", custom_dirs=[tmp_path])


class TestSystemHardening:
    def test_ext4_failure_raises_image_error(self, tmp_path, monkeypatch):
        builder = ImageBuilder(tmp_path / "build")
        rootfs = tmp_path / "rootfs"
        rootfs.mkdir()
        monkeypatch.setattr("ebuild.system.image.IS_WINDOWS", False)
        monkeypatch.setattr("ebuild.system.image._has_command", lambda _n: True)

        def fake_run(cmd, *args, **kwargs):
            if cmd[0] == "mkfs.ext4":
                return subprocess.CompletedProcess(cmd, 1, b"", b"disk full")
            return subprocess.CompletedProcess(cmd, 0, b"", b"")

        monkeypatch.setattr("ebuild.system.image.subprocess.run", fake_run)
        with pytest.raises(ImageError, match="mkfs.ext4 failed: disk full"):
            builder.create(rootfs, image_format="ext4", image_size_mb=8, label="test")

    def test_image_rejects_non_positive_size_and_unsafe_label(self, tmp_path):
        builder = ImageBuilder(tmp_path / "build")
        rootfs = tmp_path / "rootfs"
        rootfs.mkdir()
        with pytest.raises(ImageError, match="positive"):
            builder.create(rootfs, image_format="raw", image_size_mb=0)
        with pytest.raises(ImageError, match="Unsafe image label"):
            builder.create(rootfs, image_format="tar", label="../escape")

    @pytest.mark.parametrize(
        "bad_user",
        [
            {"name": "bob:0:0"},
            {"name": "bob\nroot2:x:0:0:r:/root:/bin/sh"},
            {"name": "bob", "shell": "/bin/sh\nevil"},
            {"name": "bob", "home": "C:/evil"},
            {"name": "bob", "home": "/../../escape"},
        ],
    )
    def test_rootfs_rejects_passwd_injection_and_home_escape(self, tmp_path, bad_user):
        rb = RootfsBuilder(tmp_path / "build")
        rb.create_skeleton()
        with pytest.raises(RootfsError):
            rb.configure_users([bad_user])

    def test_rootfs_rejects_newline_in_hostname(self, tmp_path):
        rb = RootfsBuilder(tmp_path / "build")
        rb.create_skeleton()
        with pytest.raises(RootfsError, match="Invalid hostname"):
            rb.configure_network("eos\n127.0.0.1 evil.com")


class TestBuildAndCLIFixes:
    def test_first_efwtool_finds_windows_exe(self, tmp_path, monkeypatch):
        build_dir = tmp_path / "_ebuild"
        exe = build_dir / "Release" / "efwtool.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")
        monkeypatch.setattr(firmware_image.sys, "platform", "win32")
        monkeypatch.setattr(firmware_image.os, "access", lambda _p, _m: True)
        assert firmware_image._first_efwtool(build_dir) == exe

    def test_find_size_tool_accepts_trailing_hyphen_prefix(self, monkeypatch):
        seen = []

        def fake_which(name):
            seen.append(name)
            return f"/opt/bin/{name}" if name == "arm-none-eabi-size" else None

        monkeypatch.setattr("ebuild.build.footprint.shutil.which", fake_which)
        assert footprint.find_size_tool("arm-none-eabi-") == "/opt/bin/arm-none-eabi-size"
        assert seen == ["arm-none-eabi-size"]

    def test_report_footprint_uses_cross_toolchain_prefix(self, tmp_path, monkeypatch):
        build_dir = tmp_path / "_build"
        build_dir.mkdir()
        exe = build_dir / ("fw.exe" if os.name == "nt" else "fw")
        exe.write_bytes(b"\x7fELF")

        seen_prefixes = []

        def fake_find_size_tool(prefix=None):
            seen_prefixes.append(prefix)
            return "/opt/bin/arm-none-eabi-size"

        monkeypatch.setattr("ebuild.build.footprint.find_size_tool", fake_find_size_tool)
        monkeypatch.setattr(
            "ebuild.build.footprint.measure",
            lambda _art, _tool=None: footprint.Footprint(text=1024, data=64, bss=128),
        )
        cfg = ProjectConfig(
            name="fw",
            version="1.0.0",
            source_dir=tmp_path,
            toolchain=ToolchainConfig(compiler="arm-none-eabi"),
            targets=[TargetConfig(name="fw", target_type="executable", sources=["main.c"])],
        )
        log = SimpleNamespace(
            info=lambda *_a, **_k: None,
            warning=lambda *_a, **_k: None,
            debug=lambda *_a, **_k: None,
        )
        commands._report_footprint(cfg, build_dir, log)
        assert seen_prefixes == ["arm-none-eabi"]

    def test_doctor_repo_checks_honors_env_override(self, tmp_path, monkeypatch):
        eos_dir = tmp_path / "eos"
        (eos_dir / ".git").mkdir(parents=True)
        monkeypatch.setenv("EBUILD_REPOS_DIR", str(tmp_path))
        monkeypatch.setattr(
            "ebuild.system.doctor.subprocess.run",
            lambda *_a, **_k: subprocess.CompletedProcess([], 0, stdout="main\n", stderr=""),
        )
        checks = {c.name: c for c in doctor.repo_checks()}
        assert checks["eos repo"].status == doctor.OK
        assert str(eos_dir) in checks["eos repo"].detail

    def test_add_command_handles_null_packages_list(self, tmp_path):
        (tmp_path / "build.yaml").write_text("name: demo\npackages: null\n", encoding="utf-8")
        recipes = tmp_path / "recipes"
        recipes.mkdir()
        (recipes / "zlib.yaml").write_text(
            "package: zlib\nversion: 1.3.1\nurl: https://example.com/zlib.tar.gz\n",
            encoding="utf-8",
        )
        result = CliRunner().invoke(
            cli, ["add", "zlib", "--config", str(tmp_path / "build.yaml")]
        )
        assert result.exit_code == 0, result.output
        data = yaml.safe_load((tmp_path / "build.yaml").read_text(encoding="utf-8"))
        assert data["packages"] == [{"name": "zlib", "version": "1.3.1"}]

    def test_native_tests_run_ninja_in_source_dir(self, tmp_path, monkeypatch):
        proj = tmp_path / "proj"
        proj.mkdir()
        build = proj / "_build"
        build.mkdir()
        exe = build / ("t_unit.exe" if os.name == "nt" else "t_unit")
        exe.write_bytes(b"")

        cfg = ProjectConfig(
            name="p",
            version="1",
            source_dir=proj,
            targets=[TargetConfig(name="t_unit", target_type="test", sources=["t.c"])],
        )
        monkeypatch.setattr(commands, "_configure_ninja_backend", lambda *a, **k: (None, {}))
        recorded_kw = []

        def fake_run(argv, *args, **kwargs):
            recorded_kw.append(kwargs)
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(commands.subprocess, "run", fake_run)
        log = SimpleNamespace(
            info=lambda *_a, **_k: None,
            step=lambda *_a, **_k: None,
            success=lambda *_a, **_k: None,
            warning=lambda *_a, **_k: None,
            debug=lambda *_a, **_k: None,
            error=lambda *_a, **_k: None,
        )
        commands._run_native_tests(cfg, list(cfg.targets), build, log, None)
        assert recorded_kw[0].get("cwd") == str(proj)

    def test_ninja_shared_library_receives_toolchain_ldflags(self, tmp_path):
        target = TargetConfig(name="mylib", target_type="shared_library", sources=["lib.c"])
        cfg = ProjectConfig(name="p", version="1.0", source_dir=tmp_path, targets=[target])
        tc = ResolvedToolchain(sysroot="/opt/sysroot", ldflags=["-Wl,--as-needed"])
        NinjaBackend(cfg, tmp_path / "build", tc).generate()
        ninja = (tmp_path / "build" / "build.ninja").read_text(encoding="utf-8")
        assert "--sysroot=/opt/sysroot" in ninja
        assert "-Wl,--as-needed" in ninja
