# ebuild — Unified Embedded Build System

[![CI](https://github.com/embeddedos-org/ebuild/actions/workflows/ci.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/ci.yml)
[![CodeQL](https://github.com/embeddedos-org/ebuild/actions/workflows/codeql.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/codeql.yml)
[![Scorecard](https://github.com/embeddedos-org/ebuild/actions/workflows/scorecard.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/scorecard.yml)
[![Release](https://github.com/embeddedos-org/ebuild/actions/workflows/release.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

ebuild is a build tool for embedded projects, written in Python. You describe a
project in a single `build.yaml`; ebuild resolves the dependency and toolchain
graph, drives an underlying build backend, and extends into firmware and
system-image workflows for embedded targets. It is part of the
[EmbeddedOS (EoS)](https://github.com/embeddedos-org) ecosystem. (`ebuild` here
is the EoS build tool and is unrelated to Gentoo's ebuild format, and to the
unrelated `ebuild` package on PyPI — this one is published as
`embeddedos-ebuild`.)

## Status

Active development; package version `3.0.1` (`pyproject.toml`). Maturity
differs by area:

| Area | Status |
|------|--------|
| `build.yaml` parsing, dependency graph, Ninja generation, CMake/Make/Meson/Cargo/Kbuild dispatch | Implemented; covered by the pytest suite |
| Packages and recipes (`add`, `install`, `search`, `update-index`) | Implemented; 10 shipped recipes in `ebuild/recipes/` |
| RTOS firmware (`ebuild firmware` for Zephyr, FreeRTOS, NuttX) | Dispatch implemented (Zephyr via `west build`); the RTOS paths are tested with a stubbed `subprocess.run`, so they are not verified end to end |
| Linux system images (`ebuild system`) | Implemented in `ebuild/system/` (rootfs, kernel, image); unit-tested, not verified end to end |
| Simulation (`ebuild sim`) | Arm Cortex-M boards run on a QEMU Cortex-M3 stand-in (`lm3s6965evb`), not on EoSim — see [docs/golden-path.md](docs/golden-path.md) |
| Model quantization (`ebuild quantize`) | CLI contract only: backends are not implemented, the command writes nothing and exits 2 — see [docs/quantize.md](docs/quantize.md) |
| Buildroot | Listed in the package description only; no implementation in `ebuild/` |

## Quick demo

New here? See **[demo.md](demo.md)** — a self-contained walkthrough that lists
the prerequisites (Python, `gcc`, and the `ninja` **pip** package), then builds
and runs a tiny "thermostat" C program end-to-end via `ebuild build`. A
troubleshooting appendix covers no-root / PEP 668 environments and building
without a system compiler.

For the path from scaffold to first simulated run, and where it differs from
the intended flow, read [docs/golden-path.md](docs/golden-path.md).

## Features

Observed in the source tree:

- **Backend dispatch** — auto-detects the project's build system and dispatches
  to CMake, Make, Meson, Cargo, or Kbuild, or generates a Ninja build with a
  `compile_commands.json` (`ebuild/build/dispatch.py`,
  `ebuild/build/ninja_backend.py`).
- **Package graph** — add, resolve, fetch, and build packages declared in
  `build.yaml`, with a lockfile and a local recipe index
  (`ebuild add`, `ebuild install`, `ebuild list-packages`, `ebuild search`,
  `ebuild update-index`; `ebuild/packages/`). Recipe precedence is
  project-local `recipes/` first, then shipped recipes, then the cached remote
  index. Shipped recipes: cJSON, FreeRTOS, littlefs, LVGL, lwIP, Mbed TLS,
  nanopb, TinyUSB, Unity, zlib.
- **Firmware & flashing** — build RTOS firmware and flash images to targets
  (`ebuild firmware`, `ebuild flash`, `ebuild monitor`; `ebuild/firmware/`).
- **System images** — root filesystem, kernel, and disk-image assembly
  (`ebuild system`; `ebuild/system/`).
- **Project scaffolding** — generate projects and boards from templates
  (`ebuild init`, `ebuild new`, `ebuild generate-project`,
  `ebuild generate-board`, `ebuild generate-boot`). Templates in
  `ebuild/templates/`: `bare-metal`, `ble-sensor`, `linux-app`, `rtos-app`,
  `safety-critical`, `secure-boot`.
- **Environment check** — `ebuild doctor` (optionally `--json`) diagnoses the
  host build environment.
- **Hardware analysis** — `ebuild analyze` reads a text description, KiCad
  or Eagle schematic, or BOM CSV and generates `board.yaml`, `boot.yaml`,
  `build.yaml`, and `eos_product_config.h` (`ebuild/eos_ai/`).
- **Layers & recipes** — EoS component trees under `layers/` (added to the
  top-level CMake build only when their `EOS_WITH_*` option is turned on) and
  package recipes under `ebuild/recipes/`.

## Pinned ePhysicalAI-PCB-Hardware-Designs validation gate

Hardware-derived generation can be wrapped by `HardwareGenerationGate` so no
output callback runs until a product's immutable ePhysicalAI-PCB-Hardware-Designs contract bundle has been
verified. A request pins the canonical ePhysicalAI-PCB-Hardware-Designs repository, full 40-character Git
commit, contract version, complete schema-set digest, receipt-schema digest,
product-bundle digest, receipt digest, and product ID.

The verifier independently checks all bundled document and evidence bytes,
source cleanliness, product and provenance consistency, known requirements and
tools, exact V0–V4 coverage, child execution states, aggregate verdicts, and
eligibility. Branches, tags, `latest`, dirty sources, missing evidence,
unavailable tools, timeouts, warnings on required checks, and every non-pass
required result deny generation. Authorization occurs before the supplied
generation callback can create or mutate output.

```python
from ebuild.eos_ai.hardware_gate import HardwareGenerationGate

result = HardwareGenerationGate().authorize_and_generate(
    verification_request,
    lambda authorization: generate_from_verified_contract(authorization),
)
```

`ebuild receipts validate` exposes the receipt check on the command line.
This is the authorization foundation for issue #156. Existing CLI generators
must not be described as contract-gated until each entry point has been routed
through this API and covered by a denial-before-mutation test.

## Where it fits in EoS

ebuild is the build tool for the other EoS components. It carries vendored
`eos` and `eBoot` snapshots under `core/`, builds the EoS packages together
(`ebuild integration`: eos, eboot, eni, eai, eipc), assembles eFirmware `.efw`
images through eFirmware's `efwtool` (`ebuild package`), and lists EoSim
simulation platforms (`ebuild platforms`). It drives native build systems
(CMake, Make, Meson, Cargo, Kbuild, `west`) rather than replacing them.

## Install

Requires Python 3.8+.

```bash
pip install -e .        # from the repo root
# or:
./install.sh            # puts the 'ebuild' command on your PATH
./install.sh --check    # verify the installation
```

Runtime dependencies (`click`, `pyyaml`, `ninja`, `jsonschema`) are installed
automatically. ebuild prefers a `ninja` binary on PATH and falls back to
`python -m ninja` if none is present, so a system ninja install is enough. The
pip `ninja` package is the fallback when no binary is on PATH.

Building a `static_library` target also invokes that Python interpreter at
build time: the generated Ninja `ar_rule` runs a small helper
(`ebuild/build/recreate_archive.py`) to recreate the archive so removed object
members cannot linger.

## Usage

```bash
ebuild info             # show what ebuild parsed from build.yaml
ebuild build            # resolve and build (auto-detects the backend)
ebuild test             # run the project's tests
ebuild build -j 4       # build independent packages concurrently
ebuild clean            # remove build artifacts
ebuild doctor           # check the host build environment
ebuild --version
```

`-j/--jobs` controls how many **packages** are built at once. Dependency order
is always honoured — a package starts only once everything it depends on has
finished — so `-j` only overlaps packages that are genuinely independent of one
another. It defaults to `1`, which builds strictly in dependency order. Note
that each package's own build may already run parallel compile jobs, so a large
`-j` can oversubscribe the machine. See
[docs/dependency-management.md](docs/dependency-management.md#parallel-package-builds).

Other commands: `configure`, `install`, `add`, `list-packages`, `search`,
`update-index`, `pipeline`, `system`, `firmware`, `flash`, `monitor`,
`package`, `package-deliverable`, `init`, `new`, `generate-project`,
`generate-board`, `generate-boot`, `analyze`, `setup`, `integration`, `qemu`,
`sim`, `platforms`, `sdk`, `quantize`, `models`, and the groups `model`
(`register`, `list`, `pin`, `show`, `verify`), `receipts` (`validate`), and
`repos` (`status`, `update`, `set-url`, `set-branch`, `link`, `unlink`). Run
`ebuild --help` for the full list and `ebuild <command> --help` for options.

### How `ebuild test` reports results

`ebuild test` reports the counts the underlying runner printed, and reports
none when it printed nothing recognisable — a number inferred from a zero exit
status would be a guess presented as a measurement.

It also treats a run that executed **no tests** as a failure. `ctest` exits `0`
when it finds nothing to run, and a `CMakeLists.txt` with `enable_testing()` and
no `add_test()` still produces a `CTestTestfile.cmake` — so the runner is found,
ctest prints `No tests were found!!!`, and trusting the exit status would report
a green suite for a project with no tests at all.

Projects that declare `type: test` targets in `build.yaml` are built and run
directly (no ctest/cargo/meson). On Windows those binaries are named
`<target>.exe`, matching the Ninja edge, and `ebuild test` asks ninja for that
path rather than the unsuffixed name.

## Test

```bash
pip install -e ".[dev]"
pytest                  # configuration in pytest.ini; runs tests/
```

CI (`.github/workflows/ci.yml`) also runs `ruff check .`, `yamllint .`, and
`mypy`. Some end-to-end tests compile C code and need a C compiler and
`ninja`; tests marked `qemu` are skipped when QEMU is not installed. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the C/CMake test commands.

## Repository layout

| Path | Contents |
|------|----------|
| `ebuild/` | The Python package: `cli/`, `build/`, `core/`, `system/`, `firmware/`, `deps/`, `packages/`, `plugins/`, `validation/`, `eos_ai/` |
| `ebuild/templates/` | Project templates used by `ebuild new` / `ebuild init` (shipped in the wheel) |
| `ebuild/recipes/` | Shipped package recipes (shipped in the wheel) |
| `core/` | Vendored snapshots of the `eos` and `eBoot` repositories, pinned in `core/UPSTREAM.yaml` and checked by `scripts/check_vendor_drift.py` |
| `layers/` | `eai`, `eni`, `eipc`, `eosuite` — component trees the top-level CMake build adds only when enabled with `-DEOS_WITH_EAI=ON`, `-DEOS_WITH_ENI=ON`, `-DEOS_WITH_EIPC=ON` (builds `layers/eipc/sdk/c`), `-DEOS_WITH_EOSUITE=ON` (skipped on Windows), or `-DEOS_WITH_ALL=ON`; all default to `OFF`, and a layer whose `CMakeLists.txt` is missing is skipped (`CMakeLists.txt`) |
| `examples/` | `hello_world`, `linux_image`, `multi_target`, `rtos_firmware`, `cortex_r5_safety`, `eradar360`, `with_packages` |
| `hardware/` | Design-intake folder for `ebuild analyze` (see `hardware/README.md`); sample board files in `hardware/board/`, the other subfolders are empty placeholders |
| `sdk/` | SDK generation support |
| `tools/`, `scripts/` | Helper scripts (golden-path timing, CAD pipeline, vendor-drift check) |
| `tests/` | pytest suite: `unit/`, `functional/`, `ebuild/`, `performance/`, `simulation/` |
| `docs/` | Documentation (published with MkDocs) |

## Documentation

Docs live under `docs/` and are published with MkDocs (`mkdocs.yml`):
<https://embeddedos-org.github.io/ebuild/>. Good starting points:

- [Architecture overview](docs/architecture.md)
- [Golden path: scaffold to first run](docs/golden-path.md)
- [Dependency management](docs/dependency-management.md)
- [Adding a board](docs/guides/adding_a_board.md),
  [customization and plugins](docs/guides/customization.md),
  [overlays](docs/guides/overlays.md)
- [Compatibility matrix](docs/compatibility.md)
- [`ebuild quantize`](docs/quantize.md) and
  [AI input formats](docs/ai-input-formats.md)
- [Changelog](CHANGELOG.md)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) (DCO sign-off, SPDX headers,
Conventional Commits, tests for new behaviour) and the
[Code of Conduct](CODE_OF_CONDUCT.md). Report security issues as described in
[SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2024-2026 EmbeddedOS (EoS)
Research Foundation.

Part of [embeddedos-org](https://github.com/embeddedos-org).
