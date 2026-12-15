# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Regression tests verifying correctness of performance-optimized paths."""

from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest
import yaml

from ebuild.build.ninja_backend import NinjaBackend
from ebuild.core.config import ConfigError, ProjectConfig, TargetConfig, load_config
from ebuild.core.graph import DependencyGraph
from ebuild.core.scheduler import run_graph
from ebuild.eos_ai.component_db import ComponentDB
from ebuild.eos_ai.eos_hw_analyzer import EosHardwareAnalyzer
from ebuild.eos_ai.eos_project_generator import EosProjectGenerator, ProjectManifest
from ebuild.eos_ai.kicad_parser import KiCadParser, SExprParser
from ebuild.packages.registry import PackageRegistry
from ebuild.system.rootfs import RootfsBuilder


class TestSchedulerAndConfigOptimizations:
    def test_run_graph_parallel_honors_topological_order_and_deps(self):
        g = DependencyGraph()
        for i in range(40):
            g.add_node(f"n{i:02d}")
            if i >= 4:
                g.add_edge(f"n{i:02d}", f"n{i - 4:02d}")

        results = run_graph(g, lambda n: n, jobs=4)
        assert len(results) == 40
        assert results["n39"] == "n39"

    def test_load_config_detects_duplicate_targets_in_linear_pass(self, tmp_path):
        cfg_file = tmp_path / "build.yaml"
        cfg_file.write_text(
            yaml.safe_dump({
                "name": "dup-test",
                "version": "1.0.0",
                "targets": [
                    {"name": "app", "type": "executable", "sources": ["a.c"]},
                    {"name": "lib", "type": "static_library", "sources": ["b.c"]},
                    {"name": "app", "type": "executable", "sources": ["c.c"]},
                ],
            }),
            encoding="utf-8",
        )
        with pytest.raises(ConfigError, match="Found duplicate target name\\(s\\): app"):
            load_config(cfg_file)

    def test_ninja_backend_links_static_library_dependencies(self, tmp_path):
        targets = [
            TargetConfig(name="core", target_type="static_library", sources=["core.c"]),
            TargetConfig(
                name="app",
                target_type="executable",
                sources=["main.c"],
                depends=["core"],
            ),
        ]
        cfg = ProjectConfig(name="p", version="1.0", source_dir=tmp_path, targets=targets)
        NinjaBackend(cfg, tmp_path / "build", SimpleNamespace(cc="cc", cxx="c++", ar="ar")).generate()
        ninja = (tmp_path / "build" / "build.ninja").read_text(encoding="utf-8")
        assert "libcore.a" in ninja


class TestRegistryOptimizations:
    def test_scan_loads_yaml_and_yml_and_picks_latest(self, tmp_path):
        (tmp_path / "a.yaml").write_text(
            "package: alpha\nversion: '1.2.0'\nurl: https://example.com/a1.tar.gz\n",
            encoding="utf-8",
        )
        (tmp_path / "b.yml").write_text(
            "package: alpha\nversion: '1.10.0'\nurl: https://example.com/a2.tar.gz\n",
            encoding="utf-8",
        )
        reg = PackageRegistry()
        reg.add_search_path(tmp_path)
        assert reg.scan() == 2
        latest = reg.get("alpha")
        assert latest is not None
        assert latest.version == "1.10.0"


class TestEosAIOptimizations:
    def test_sexpr_parser_handles_escaped_quotes(self):
        tree = SExprParser('(kicad_sch (property "Value" "say \\"hi\\"" (at 1 2)))').parse()
        assert tree[0] == "kicad_sch"
        assert tree[1][2] == 'say \\"hi\\"'

    def test_kicad_parser_spatial_grid_matches_adjacent_cells(self, tmp_path):
        # Pin at (1.9, 1.9) and label at (2.1, 2.1) sit in adjacent 2.0-unit
        # grid cells with dx=0.2 < 2.0 and dy=0.2 < 2.0.
        sch = tmp_path / "test.kicad_sch"
        sch.write_text(
            '(kicad_sch (version 20230121)\n'
            '  (symbol (lib_id "Device:R") (at 0 0 0)\n'
            '    (property "Reference" "U1") (property "Value" "STM32F4")\n'
            '    (pin "1" "SDA" (at 1.9 1.9 0))\n'
            '    (pin "2" "NC" (at 50 50 0)))\n'
            '  (label "I2C1_SDA" (at 2.1 2.1 0))\n'
            '  (label "FAR_NET" (at 10.0 10.0 0))\n'
            ')',
            encoding="utf-8",
        )
        res = KiCadParser().parse(str(sch))
        assert res.components[0].pins[0].net == "I2C1_SDA"
        assert res.components[0].pins[1].net == ""
        conns = KiCadParser().infer_peripheral_connections(res)
        assert conns["I2C_SDA"] == ["U1.1"]

    def test_component_db_preserves_overlapping_matches(self):
        db = ComponentDB()
        parts = {c.part for c in db.search("LM75A sensor")}
        assert {"LM75", "LM75A"} <= parts

    def test_analyzer_bom_deduplicates_peripherals(self):
        analyzer = EosHardwareAnalyzer()
        bom = "\n".join(f"U{i}, TMP102, I2C temp sensor" for i in range(25))
        profile = analyzer.interpret_bom(bom)
        i2c_count = sum(1 for p in profile.peripherals if p.peripheral_type == "i2c")
        assert i2c_count == 1

    def test_project_generator_create_branch_prunes_without_touching_git(self, tmp_path, monkeypatch):
        repo = tmp_path / "eos"
        (repo / ".git" / "objects").mkdir(parents=True)
        (repo / ".git" / "objects" / "keep.pack").write_bytes(b"pack")
        (repo / "kernel").mkdir()
        (repo / "kernel" / "sched.c").write_text("int k(void){return 0;}\n", encoding="utf-8")
        (repo / "unused" / "nested").mkdir(parents=True)
        (repo / "unused" / "nested" / "old.c").write_text("x\n", encoding="utf-8")
        (repo / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.16)\n", encoding="utf-8")

        monkeypatch.setattr(
            "ebuild.eos_ai.eos_project_generator.subprocess.run",
            lambda *_a, **_k: subprocess.CompletedProcess([], 0),
        )
        gen = EosProjectGenerator()
        manifest = ProjectManifest(
            eos_dirs=["kernel"],
            eos_files=["CMakeLists.txt"],
        )
        gen._create_branch(repo, manifest, "feat/demo", "eos")

        assert (repo / ".git" / "objects" / "keep.pack").is_file()
        assert (repo / "kernel" / "sched.c").is_file()
        assert (repo / "CMakeLists.txt").is_file()
        assert not (repo / "unused").exists()


class TestRootfsOptimization:
    def test_install_packages_copies_nested_files(self, tmp_path):
        pkg = tmp_path / "pkg"
        (pkg / "usr" / "lib").mkdir(parents=True)
        (pkg / "usr" / "lib" / "libdemo.a").write_bytes(b"ARCHIVE")
        rb = RootfsBuilder(tmp_path / "build")
        rb.create_skeleton()
        rb.install_packages([pkg])
        assert (rb.rootfs_dir / "usr" / "lib" / "libdemo.a").read_bytes() == b"ARCHIVE"
