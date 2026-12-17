# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Directed Acyclic Graph for build dependency resolution.

Provides topological sorting, cycle detection, and dependency
queries for build target ordering.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Set


class CycleError(Exception):
    """Raised when a dependency cycle is detected in the build graph."""


class DependencyGraph:
    """A DAG representing build target dependencies.

    Nodes are target names (strings). An edge from A → B means
    "A depends on B" (B must be built before A).
    """

    def __init__(self) -> None:
        self._adj: Dict[str, Set[str]] = defaultdict(set)
        self._rev_adj: Dict[str, Set[str]] = defaultdict(set)
        self._nodes: Set[str] = set()

    def add_node(self, name: str) -> None:
        """Register a build target node."""
        self._nodes.add(name)

    def add_edge(self, dependent: str, dependency: str) -> None:
        """Add a dependency edge: *dependent* depends on *dependency*.

        Both nodes are auto-registered if not already present.
        """
        self._nodes.add(dependent)
        self._nodes.add(dependency)
        self._adj[dependent].add(dependency)
        self._rev_adj[dependency].add(dependent)

    @property
    def nodes(self) -> Set[str]:
        return set(self._nodes)

    def dependencies_of(self, node: str) -> Set[str]:
        """Return direct dependencies of *node*."""
        return set(self._adj.get(node, set()))

    def dependents_of(self, node: str) -> Set[str]:
        """Return nodes that directly depend on *node*."""
        return set(self._rev_adj.get(node, set()))

    def all_dependencies(self, node: str) -> Set[str]:
        """Return the transitive closure of dependencies for *node*."""
        visited: Set[str] = set()
        stack = list(self._adj.get(node, set()))
        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            stack.extend(self._adj.get(current, set()))
        return visited

    def topological_sort(self) -> List[str]:
        """Return nodes in build order (dependencies first).

        Uses Kahn's algorithm. Raises CycleError if a cycle exists.

        Independent targets are emitted in sorted name order so the result
        is stable across processes. Walking ``self._nodes`` (a set) directly
        made ``ebuild info`` and generated ``build.ninja`` files change
        between runs even when the graph had not.
        """
        in_degree: Dict[str, int] = {n: len(self._adj.get(n, set())) for n in self._nodes}

        # Ready nodes must be sorted: set iteration order is not part of
        # the language spec, and dependents are already sorted below.
        queue: deque[str] = deque()
        for node in sorted(self._nodes):
            if in_degree.get(node, 0) == 0:
                queue.append(node)

        result: List[str] = []
        while queue:
            node = queue.popleft()
            result.append(node)
            for dependent in sorted(self._rev_adj.get(node, set())):
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)

        if len(result) != len(self._nodes):
            built = set(result)
            cycle_members = self._cycle_members(self._nodes - built)
            raise CycleError(
                f"Dependency cycle detected among targets: {', '.join(sorted(cycle_members))}"
            )

        return result

    def _cycle_members(self, unbuilt: Set[str]) -> Set[str]:
        """Nodes of *unbuilt* that lie on a dependency cycle.

        Kahn's algorithm leaves behind every node it could not order: the
        cycle itself, plus every target that merely depends on the cycle,
        directly or not. Only a node that can reach itself again through
        its dependencies is part of a cycle.

        That is exactly a node whose strongly connected component has more
        than one node, or that depends on itself. Tarjan's algorithm finds
        the components in one pass over the unbuilt nodes and edges; a
        search from every node took quadratic time when many targets sat
        behind a cycle. It is iterative so that a long dependency chain
        cannot exhaust the recursion limit.
        """
        index: Dict[str, int] = {}
        low: Dict[str, int] = {}
        stack: List[str] = []
        on_stack: Set[str] = set()
        members: Set[str] = set()

        for root in unbuilt:
            if root in index:
                continue
            index[root] = low[root] = len(index)
            stack.append(root)
            on_stack.add(root)
            work = [(root, iter(self._adj.get(root, ())))]
            while work:
                node, deps = work[-1]
                for dep in deps:
                    if dep not in unbuilt:
                        continue
                    if dep not in index:
                        index[dep] = low[dep] = len(index)
                        stack.append(dep)
                        on_stack.add(dep)
                        work.append((dep, iter(self._adj.get(dep, ()))))
                        break
                    if dep in on_stack and index[dep] < low[node]:
                        low[node] = index[dep]
                else:
                    work.pop()
                    if work:
                        parent = work[-1][0]
                        if low[node] < low[parent]:
                            low[parent] = low[node]
                    if low[node] == index[node]:
                        component = []
                        while True:
                            member = stack.pop()
                            on_stack.discard(member)
                            component.append(member)
                            if member == node:
                                break
                        if len(component) > 1 or node in self._adj.get(node, ()):
                            members.update(component)
        return members

    def validate(self) -> None:
        """Check the graph for cycles. Raises CycleError if found."""
        self.topological_sort()

    def __repr__(self) -> str:
        edges = []
        for node, deps in sorted(self._adj.items()):
            for dep in sorted(deps):
                edges.append(f"{node} -> {dep}")
        return f"DependencyGraph(nodes={sorted(self._nodes)}, edges=[{', '.join(edges)}])"


def build_dependency_graph(targets: list) -> DependencyGraph:
    """Construct a DependencyGraph from a list of TargetConfig objects.

    Args:
        targets: List of TargetConfig with .name and .depends attributes.

    Returns:
        A populated and validated DependencyGraph.
    """
    graph = DependencyGraph()
    for target in targets:
        graph.add_node(target.name)
    for target in targets:
        for dep in target.depends:
            graph.add_edge(target.name, dep)
    graph.validate()
    return graph
