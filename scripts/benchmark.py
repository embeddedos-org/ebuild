#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 EoS Project

"""Benchmark ebuild start-up, config loading and Ninja generation.

Measures the checkout named by ``--root`` (default: this repository), so
the same script can compare two trees::

    git worktree add ../ebuild-master master
    python scripts/benchmark.py --root ../ebuild-master --json before.json
    python scripts/benchmark.py --json after.json
    python scripts/benchmark.py --compare before.json after.json

Every sample runs in a fresh interpreter with ``--root`` first on
``PYTHONPATH``, so module caches from one sample cannot speed up the next
and an installed copy of ebuild is not measured by mistake (each sample
reports which ``ebuild/__init__.py`` it imported). Timings are the median
of ``--repeat`` samples. Peak memory is tracemalloc's peak for the measured
call, which counts Python allocations only; it comes from separate samples
because tracemalloc slows allocation-heavy code enough to distort timings.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

# Synthetic projects: (targets, sources per target). "small" is the size of
# a typical firmware project; "large" stresses per-target and per-source
# costs.
PROJECTS = {"small": (20, 10), "large": (500, 50)}

# Runs inside the child interpreter.
# argv: root, trace (0/1), mode, targets, sources, workdir.
_CHILD = r"""
import json, sys, time, tracemalloc
from pathlib import Path
root, trace, mode = sys.argv[1], sys.argv[2] == "1", sys.argv[3]
if mode == "import":
    t0 = time.perf_counter()
    import ebuild.cli.commands  # noqa: F401
    elapsed = time.perf_counter() - t0
    import ebuild
    print(json.dumps({"seconds": elapsed, "peak_bytes": None,
                      "module": ebuild.__file__}))
    raise SystemExit
n_targets, n_sources, work = int(sys.argv[4]), int(sys.argv[5]), Path(sys.argv[6])
import ebuild
from ebuild.core.config import load_config
config_path = work / "build.yaml"
if mode == "load":
    if trace:
        tracemalloc.start()
    t0 = time.perf_counter()
    load_config(config_path)
elif mode == "ninja":
    from ebuild.build.ninja_backend import NinjaBackend
    from ebuild.build.toolchain import ResolvedToolchain
    cfg = load_config(config_path)
    backend = NinjaBackend(cfg, work / "_build", ResolvedToolchain())
    if trace:
        tracemalloc.start()
    t0 = time.perf_counter()
    backend.generate()
elapsed = time.perf_counter() - t0
peak = tracemalloc.get_traced_memory()[1] if trace else None
print(json.dumps({"seconds": elapsed, "peak_bytes": peak,
                  "module": ebuild.__file__}))
"""


def _write_project(work: Path, n_targets: int, n_sources: int) -> None:
    """Write a build.yaml with a chain of dependent targets."""
    lines = ["project:", "  name: bench", "  version: '1.0'", "targets:"]
    for i in range(n_targets):
        kind = "executable" if i % 4 == 0 else "static_library"
        lines += [f"  - name: t{i}", f"    type: {kind}", "    sources:"]
        lines += [f"      - src/t{i}/f{j}.c" for j in range(n_sources)]
        lines += ["    includes: [include, src/t%d]" % i,
                  "    cflags: [-O2, -Wall]", "    defines: [FOO=1]"]
        deps = [f"t{k}" for k in range(max(0, i - 3), i)]
        if deps:
            lines.append(f"    depends: [{', '.join(deps)}]")
    (work / "build.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _sample(root: Path, args: list, trace: bool = False) -> dict:
    """Run one measurement in a fresh interpreter and return its result."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    proc = subprocess.run(
        [sys.executable, "-c", _CHILD, str(root), "1" if trace else "0", *args],
        capture_output=True, text=True, env=env, cwd=str(root), check=True,
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _measure(root: Path, args: list, repeat: int) -> dict:
    """Median seconds over *repeat* fresh samples, plus peak memory.

    Peak memory is the largest of three traced samples, taken separately
    from the timed ones.
    """
    _sample(root, args)  # warm the OS file cache and .pyc files
    samples = [_sample(root, args) for _ in range(repeat)]
    traced = [_sample(root, args, trace=True) for _ in range(3)] if args[0] != "import" else []
    module = {s["module"] for s in samples + traced}
    expected = str((root / "ebuild" / "__init__.py").resolve())
    if {str(Path(m).resolve()) for m in module} != {expected}:
        raise SystemExit(f"measured the wrong ebuild: {module} (expected {expected})")
    peaks = [s["peak_bytes"] for s in traced]
    return {
        "median_s": statistics.median(s["seconds"] for s in samples),
        "min_s": min(s["seconds"] for s in samples),
        "peak_bytes": max(peaks) if peaks else None,
        "repeat": repeat,
    }


def run(root: Path, repeat: int) -> dict:
    """Measure every benchmark against the checkout at *root*."""
    results = {"cli_import": _measure(root, ["import"], repeat)}
    for name, (n_targets, n_sources) in PROJECTS.items():
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            _write_project(work, n_targets, n_sources)
            for mode in ("load", "ninja"):
                args = [mode, str(n_targets), str(n_sources), str(work)]
                results[f"{mode}_{name}"] = _measure(root, args, repeat)
    return results


def _fmt_bytes(value) -> str:
    return "-" if value is None else f"{value / 1048576:.2f} MiB"


def compare(before: dict, after: dict) -> str:
    """Render a Markdown table comparing two result files."""
    rows = ["| Benchmark | Before | After | Speed-up | Peak mem before | Peak mem after |",
            "|---|---:|---:|---:|---:|---:|"]
    for key in before:
        if key not in after:
            continue
        b, a = before[key], after[key]
        rows.append(
            f"| {key} | {b['median_s'] * 1000:.1f} ms | {a['median_s'] * 1000:.1f} ms "
            f"| {b['median_s'] / a['median_s']:.2f}x | {_fmt_bytes(b['peak_bytes'])} "
            f"| {_fmt_bytes(a['peak_bytes'])} |"
        )
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="ebuild checkout to measure (default: this repository)")
    parser.add_argument("--repeat", type=int, default=7, help="samples per benchmark")
    parser.add_argument("--json", type=Path, help="write results to this file")
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"),
                        help="print a comparison table of two result files and exit")
    args = parser.parse_args()

    if args.compare:
        before, after = (json.loads(p.read_text(encoding="utf-8")) for p in args.compare)
        print(compare(before, after))
        return 0

    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    results = run(args.root.resolve(), args.repeat)
    for key, value in results.items():
        print(f"{key:12s} median {value['median_s'] * 1000:9.1f} ms   "
              f"peak {_fmt_bytes(value['peak_bytes'])}")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
