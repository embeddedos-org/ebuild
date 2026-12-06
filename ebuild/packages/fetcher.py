# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Package fetcher — downloads, verifies, and extracts source archives.

Handles HTTP/HTTPS downloads, SHA-256 checksum verification, and
tar/zip extraction into the package cache directory.
"""

from __future__ import annotations

import hashlib
import hmac
import stat
import tarfile
import zipfile
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
from urllib.request import urlretrieve

from ebuild.packages.recipe import PackageRecipe


class FetchError(Exception):
    """Raised when a package cannot be fetched or verified."""


class PackageFetcher:
    """Downloads and extracts package source archives.

    Downloads are cached so repeated builds don't re-download.
    Checksums are verified to ensure integrity.
    """

    def __init__(self, download_dir: str | Path) -> None:
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)

    def fetch(self, recipe: PackageRecipe, extract_to: str | Path) -> Path:
        """Fetch a package: download archive, verify checksum, extract.

        Args:
            recipe: The package recipe describing what to fetch.
            extract_to: Directory to extract source into.

        Returns:
            Path to the extracted source directory.

        Raises:
            FetchError: If download or verification fails.
        """
        # PackageRecipe.validate() rejects a recipe without a checksum, but
        # fetch() is reachable with a hand-built recipe too, so refuse here as
        # well rather than falling through to an unverified extract.
        if not recipe.checksum:
            raise FetchError(
                f"Refusing to fetch {recipe.name} v{recipe.version}: the recipe "
                f"carries no checksum, so there is nothing to verify the "
                f"download against."
            )

        archive_path = self._download(recipe)
        if recipe.checksum:
            try:
                self._verify_checksum(archive_path, recipe.checksum)
            except FetchError:
                # A mismatching archive is worthless, and _download()
                # short-circuits on existence — leaving it in the cache made
                # every later build fail with the same error until someone
                # deleted it by hand. Drop it so a retry re-downloads.
                archive_path.unlink(missing_ok=True)
                raise
        extract_path = Path(extract_to)
        self._extract(archive_path, extract_path)
        return extract_path

    def _download(self, recipe: PackageRecipe) -> Path:
        """Download the source archive if not already cached."""
        if not recipe.url:
            raise FetchError(f"No URL specified for package {recipe.name}")
        if not recipe.url.startswith("https://"):
            raise FetchError(
                f"Invalid URL scheme for {recipe.name}: {recipe.url} "
                f"(only https:// is allowed)"
            )

        archive_path = self._archive_path(recipe)
        if archive_path is None:
            raise FetchError(f"Could not derive filename from URL: {recipe.url}")

        if archive_path.exists():
            return archive_path

        archive_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            urlretrieve(recipe.url, str(archive_path))
        except Exception as e:
            archive_path.unlink(missing_ok=True)
            raise FetchError(
                f"Failed to download {recipe.name} v{recipe.version} "
                f"from {recipe.url}: {e}"
            )

        return archive_path

    def _verify_checksum(self, archive_path: Path, checksum: str) -> None:
        """Verify SHA-256 checksum of a downloaded archive."""
        expected = checksum.strip()
        if expected.lower().startswith("sha256:"):
            expected = expected[7:]
        expected = expected.lower()

        sha256 = hashlib.sha256()
        with open(archive_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)

        actual = sha256.hexdigest()
        if not hmac.compare_digest(actual, expected):
            raise FetchError(
                f"Checksum mismatch for {archive_path.name}:\n"
                f"  expected: {expected}\n"
                f"  actual:   {actual}"
            )

    def _extract(self, archive_path: Path, extract_to: Path) -> None:
        """Extract a tar.gz, tar.bz2, tar.xz, or .zip archive."""
        extract_to.mkdir(parents=True, exist_ok=True)

        name = archive_path.name.lower()
        try:
            if name.endswith((".tar.gz", ".tgz")):
                with tarfile.open(archive_path, "r:gz") as tar:
                    self._extract_tar(tar, extract_to)
            elif name.endswith((".tar.bz2", ".tbz2")):
                with tarfile.open(archive_path, "r:bz2") as tar:
                    self._extract_tar(tar, extract_to)
            elif name.endswith((".tar.xz", ".txz")):
                with tarfile.open(archive_path, "r:xz") as tar:
                    self._extract_tar(tar, extract_to)
            elif name.endswith(".zip"):
                with zipfile.ZipFile(archive_path, "r") as zf:
                    self._extract_zip(zf, extract_to)
            else:
                raise FetchError(f"Unsupported archive format: {archive_path.name}")
        except FetchError:
            raise
        except (tarfile.TarError, zipfile.BadZipFile, OSError) as e:
            raise FetchError(f"Failed to extract {archive_path.name}: {e}")

    @staticmethod
    def _path_is_within(base: Path, target: Path) -> bool:
        """Return True if *target* resolves strictly inside *base*.

        Uses Path.relative_to rather than a string prefix check so that
        ``/tmp/extract-evil`` is not treated as inside ``/tmp/extract``.
        """
        try:
            target.resolve().relative_to(base.resolve())
            return True
        except ValueError:
            return False

    def _extract_tar(self, tar: tarfile.TarFile, extract_to: Path) -> None:
        """Extract a tar archive, compatible with Python 3.8–3.11 and 3.12+.

        ``filter='data'`` (CVE-2007-4559 mitigation) was added in Python 3.12.
        README and pyproject.toml claim support for Python 3.8+, so older
        interpreters must extract without that keyword and with an explicit
        member-path check instead.
        """
        if hasattr(tarfile, "data_filter"):
            try:
                tar.extractall(extract_to, filter="data")
            except Exception as e:
                # 3.12+ raises FilterError / OutsideDestinationError for
                # members that would extract outside extract_to.
                err_name = type(e).__name__
                if "Filter" in err_name or "Outside" in err_name or "Absolute" in err_name:
                    raise FetchError(f"Tar path traversal detected: {e}") from e
                raise
            return

        extract_root = extract_to.resolve()
        members = tar.getmembers()
        for member in members:
            parts = member.name.replace("\\", "/").split("/")
            if any(p == ".." for p in parts):
                raise FetchError(f"Tar path traversal detected: {member.name}")
            dest = extract_to / member.name
            if not self._path_is_within(extract_root, dest):
                raise FetchError(f"Tar path traversal detected: {member.name}")
            if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
                raise FetchError(f"Unsupported special tar member rejected: {member.name}")
            if member.issym() or member.islnk():
                if Path(member.linkname).is_absolute():
                    raise FetchError(
                        f"Tar link path traversal detected: {member.name} -> {member.linkname}"
                    )
                # Hardlink targets in tar are archive-root-relative; symlinks are relative to dest.parent.
                link_base = extract_to if member.islnk() else dest.parent
                link_dest = link_base / member.linkname
                if not self._path_is_within(extract_root, link_dest):
                    raise FetchError(
                        f"Tar link path traversal detected: {member.name} -> {member.linkname}"
                    )
        # Extract directories and regular files before links so a symlink cannot
        # redirect a later file write outside extract_root.
        non_links = [m for m in members if not (m.issym() or m.islnk())]
        links = [m for m in members if m.issym() or m.islnk()]
        tar.extractall(extract_to, members=non_links)
        tar.extractall(extract_to, members=links)

    def _extract_zip(self, zf: zipfile.ZipFile, extract_to: Path) -> None:
        """Extract a zip archive after rejecting path-traversal and symlink members."""
        extract_root = extract_to.resolve()
        for info in zf.infolist():
            member = info.filename
            if stat.S_ISLNK(info.external_attr >> 16):
                raise FetchError(f"Zip symlink rejected: {member}")
            normalized = member.replace("\\", "/")
            if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
                raise FetchError(f"Zip path traversal detected: {member}")
            if ".." in normalized.split("/"):
                raise FetchError(f"Zip path traversal detected: {member}")
            if not self._path_is_within(extract_root, extract_to / member):
                raise FetchError(f"Zip path traversal detected: {member}")
        zf.extractall(extract_to)

    def _archive_filename(self, recipe: PackageRecipe) -> str:
        """Derive archive filename from recipe URL, ignoring query/fragment."""
        parsed = urlparse(recipe.url)
        url_path = parsed.path.rstrip("/")
        filename = url_path.split("/")[-1] if url_path else ""
        if filename in ("", ".", "..") or "\\" in filename:
            return ""
        return filename

    def _archive_path(self, recipe: PackageRecipe) -> Optional[Path]:
        """Cache path for *recipe*'s archive, namespaced by package slug.

        The URL basename alone does not identify a package. GitHub tag
        archives — ``.../archive/refs/tags/v2.9.3.tar.gz``, the form used by
        ``recipes/littlefs.yaml`` — reduce to ``v2.9.3.tar.gz`` and carry no
        package name, so two recipes sharing a tag would map to the same file
        in the flat download directory. Namespacing by ``recipe.slug``
        (name-version) keeps each package separate and matches the layout
        PackageCache already uses.

        Returns None when no filename can be derived from the URL.
        """
        filename = self._archive_filename(recipe)
        if not filename:
            return None
        slug = recipe.slug
        if "/" in slug or "\\" in slug or ".." in slug or ":" in slug:
            raise FetchError(f"Unsafe package slug '{slug}' for download cache.")
        candidate = self.download_dir / slug / filename
        if not self._path_is_within(self.download_dir, candidate):
            raise FetchError(f"Unsafe archive cache path for '{slug}'.")
        return candidate

    def is_downloaded(self, recipe: PackageRecipe) -> bool:
        """Check if the archive is already downloaded."""
        archive_path = self._archive_path(recipe)
        return archive_path is not None and archive_path.exists()
