# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Unit tests for the build dependency graph.

These tests import only ebuild.core.graph (no yaml/click) so they run on a
bare Python install. They replace a previous placeholder that did not
exercise the graph at all.
"""

from types import SimpleNamespace

import pytest

from ebuild.core.graph import (
    CycleError,
    DependencyGraph,
    build_dependency_graph,
)


class TestDependencyGraph:
    def test_empty_graph(self):
        assert DependencyGraph().topological_sort() == []

    def test_single_node(self):
        graph = DependencyGraph()
        graph.add_node("app")
        assert graph.topological_sort() == ["app"]

    def test_linear_chain(self):
        graph = DependencyGraph()
        graph.add_edge("app", "lib")
        graph.add_edge("lib", "core")
        assert graph.topological_sort() == ["core", "lib", "app"]

    def test_diamond_dependency(self):
        graph = DependencyGraph()
        graph.add_edge("app", "liba")
        graph.add_edge("app", "libb")
        graph.add_edge("liba", "core")
        graph.add_edge("libb", "core")
        assert graph.topological_sort() == ["core", "liba", "libb", "app"]

    def test_independent_nodes_have_stable_order(self):
        """Unrelated targets must come out in sorted order, not hash order.

        Nodes are inserted out of alphabetical order on purpose. Without a
        sorted ready queue the result follows set iteration order, which is
        not part of the language spec and is not alphabetical here.
        """
        graph = DependencyGraph()
        for name in ["z", "m", "a", "y", "b"]:
            graph.add_node(name)
        assert graph.topological_sort() == ["a", "b", "m", "y", "z"]

    def test_cycle_raises(self):
        graph = DependencyGraph()
        graph.add_edge("a", "b")
        graph.add_edge("b", "a")
        with pytest.raises(CycleError, match="a, b"):
            graph.topological_sort()

    def test_cycle_error_names_only_targets_on_the_cycle(self):
        """Targets that only depend on a cycle are not part of it."""
        graph = DependencyGraph()
        graph.add_edge("a", "b")
        graph.add_edge("b", "a")
        graph.add_edge("app", "a")        # depends on the cycle
        graph.add_edge("tests", "app")    # depends on it indirectly
        graph.add_edge("a", "core")       # the cycle depends on this
        with pytest.raises(CycleError) as info:
            graph.topological_sort()
        assert str(info.value).endswith("among targets: a, b")

    def test_cycle_error_with_two_cycles_and_a_target_between_them(self):
        graph = DependencyGraph()
        graph.add_edge("a", "b")
        graph.add_edge("b", "a")
        graph.add_edge("mid", "a")        # downstream of the first cycle
        graph.add_edge("x", "mid")        # the second cycle depends on mid
        graph.add_edge("x", "y")
        graph.add_edge("y", "x")
        graph.add_edge("self", "self")
        with pytest.raises(CycleError) as info:
            graph.topological_sort()
        assert str(info.value).endswith("among targets: a, b, self, x, y")

    def test_cycle_behind_a_long_chain_names_only_the_cycle(self):
        """Many targets behind a cycle: no deep recursion, no quadratic search.

        Searching from every unbuilt target took about 28 s for this graph
        at 4000 targets; a recursive search would hit the recursion limit.
        """
        graph = DependencyGraph()
        count = 5000
        for i in range(1, count):
            graph.add_edge(f"t{i:05d}", f"t{i - 1:05d}")
        graph.add_edge("t00000", "t00001")
        with pytest.raises(CycleError) as info:
            graph.topological_sort()
        assert str(info.value).endswith("among targets: t00000, t00001")

    def test_long_cycle_names_every_member(self):
        graph = DependencyGraph()
        count = 5000
        for i in range(count):
            graph.add_edge(f"c{i:05d}", f"c{(i + 1) % count:05d}")
        graph.add_edge("app", "c00000")
        with pytest.raises(CycleError) as info:
            graph.topological_sort()
        named = str(info.value).split("among targets: ", 1)[1].split(", ")
        assert named == [f"c{i:05d}" for i in range(count)]

    def test_self_cycle_raises(self):
        graph = DependencyGraph()
        graph.add_edge("app", "app")
        with pytest.raises(CycleError, match="app"):
            graph.topological_sort()

    def test_all_dependencies_is_transitive(self):
        graph = DependencyGraph()
        graph.add_edge("app", "lib")
        graph.add_edge("lib", "core")
        assert graph.all_dependencies("app") == {"lib", "core"}
        assert graph.all_dependencies("core") == set()

    def test_dependents_of(self):
        graph = DependencyGraph()
        graph.add_edge("app", "lib")
        graph.add_edge("test", "lib")
        assert graph.dependents_of("lib") == {"app", "test"}
        assert graph.dependents_of("app") == set()


class TestBuildDependencyGraph:
    def test_orders_targets_from_config_objects(self):
        targets = [
            SimpleNamespace(name="app", depends=["lib"]),
            SimpleNamespace(name="lib", depends=["core"]),
            SimpleNamespace(name="core", depends=[]),
        ]
        graph = build_dependency_graph(targets)
        assert graph.topological_sort() == ["core", "lib", "app"]

    def test_cycle_in_targets_raises(self):
        targets = [
            SimpleNamespace(name="a", depends=["b"]),
            SimpleNamespace(name="b", depends=["a"]),
        ]
        with pytest.raises(CycleError):
            build_dependency_graph(targets)
