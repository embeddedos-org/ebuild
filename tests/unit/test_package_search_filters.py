# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""``PackageRepository.search`` normalises its filters once per search.

The build-system and license filters were stripped and lower-cased again for
every package in the index. They are now normalised before the loop; these
tests pin that every combination of query and filters selects exactly the
packages it selected before, in the same order.
"""

import itertools

from ebuild.packages.repository import PackageInfo, PackageRepository


def _reference_search(repo, query="", build_system=None, license_filter=None):
    """The search loop as it was written before, kept as the reference."""
    effective_lic = license_filter
    query_lower = query.strip().lower()
    results = []
    for info in sorted(repo._index.values(), key=lambda p: p.name):
        if query_lower:
            name_match = query_lower in info.name.lower()
            desc_match = query_lower in info.description.lower()
            lic_match = query_lower in info.license.lower()
            if not (name_match or desc_match or lic_match):
                continue
        if build_system and info.build_system.lower() != build_system.strip().lower():
            continue
        if effective_lic and effective_lic.strip().lower() not in info.license.lower():
            continue
        results.append(info)
    return results


def _repo():
    repo = PackageRepository()
    packages = [
        ("zlib", "Compression library", "Zlib", "cmake"),
        ("mbedtls", "TLS and crypto", "Apache-2.0", "CMake"),
        ("littlefs", "Fail-safe filesystem", "BSD-3-Clause", "make"),
        ("lwip", "Lightweight TCP/IP", "BSD-3-Clause", "meson"),
        ("cjson", "JSON parser", "MIT", "cmake"),
        ("freertos", "Real-time kernel", "MIT", "Make"),
        ("nolicense", "", "", "cmake"),
    ]
    for name, description, lic, build in packages:
        repo._index[name] = PackageInfo(name=name, version="1.0.0",
                                        description=description, license=lic,
                                        build_system=build)
    return repo


def test_every_filter_combination_selects_what_it_did_before():
    repo = _repo()
    queries = ["", "  ", "crypto", "BSD", "mit", "zzz"]
    builds = [None, "", "   ", "cmake", " CMake ", "make", "meson", "ninja"]
    licenses = [None, "", "   ", "mit", " BSD ", "apache", "GPL"]
    for query, build, lic in itertools.product(queries, builds, licenses):
        got = repo.search(query, build_system=build, license_filter=lic)
        want = _reference_search(repo, query, build, lic)
        assert got == want, (query, build, lic)


def test_filters_still_match_case_and_space_insensitively():
    repo = _repo()
    names = [p.name for p in repo.search("", build_system="  CMAKE ")]
    assert names == ["cjson", "mbedtls", "nolicense", "zlib"]
    names = [p.name for p in repo.search("", license_filter=" bsd ")]
    assert names == ["littlefs", "lwip"]


def test_a_blank_license_filter_still_matches_a_package_without_one():
    repo = _repo()
    names = [p.name for p in repo.search("", license_filter="  ")]
    assert "nolicense" in names
    assert len(names) == len(repo._index)


class _CountingStr(str):
    """A filter value that counts how often it is normalised."""

    calls = 0

    def strip(self, *args):
        type(self).calls += 1
        return str.strip(self, *args)


def test_each_filter_is_normalised_once_whatever_the_index_size():
    repo = _repo()
    for i in range(200):
        name = f"extra{i:03d}"
        repo._index[name] = PackageInfo(name=name, version="1.0.0",
                                        license="MIT", build_system="cmake")
    _CountingStr.calls = 0
    repo.search("", build_system=_CountingStr(" CMake "),
                license_filter=_CountingStr("mit"))

    assert _CountingStr.calls == 2
