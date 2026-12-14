# ebuild — Unified Embedded Build System

[![CI](https://github.com/embeddedos-org/ebuild/actions/workflows/ci.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/ci.yml)
[![CodeQL](https://github.com/embeddedos-org/ebuild/actions/workflows/codeql.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/codeql.yml)
[![Scorecard](https://github.com/embeddedos-org/ebuild/actions/workflows/scorecard.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/scorecard.yml)
[![Release](https://github.com/embeddedos-org/ebuild/actions/workflows/release.yml/badge.svg)](https://github.com/embeddedos-org/ebuild/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

ebuild is a unified embedded build system written in Python. You describe a
project in a single `build.yaml`; ebuild resolves the dependency and toolchain
graph and drives an underlying build backend, then extends into firmware and
system-image workflows for embedded targets. It is part of the
[EmbeddedOS (EoS)](https://github.com/embeddedos-org) ecosystem. (`ebuild` here
is the EoS build tool and is unrelated to Gentoo's ebuild format.)

## ⚡ Quick Demo

New here? See **[demo.md](demo.md)** — a 5-minute, self-contained walkthrough
that lists the prerequisites (Python, `gcc`, and the `ninja` **pip** package),
then builds and runs a tiny "thermostat" C program end-to-end via `ebuild
build`. A troubleshooting appendix covers no-root / PEP 668 environments and
building without a system compiler.

## Features

Observed in the source tree:

- **Backend dispatch** — auto-detects the project's build system and dispatches
  to CMake, Make, Meson, Cargo, or Kbuild, or generates a Ninja build
  (`ebuild/build/dispatch.py`, `ebuild/build/ninja_backend.py`). Per the package
  metadata, its target scope also includes Buildroot, Zephyr, FreeRTOS, and
  NuttX.
- **Package graph** — install and list project packages
  (`ebuild add`, `ebuild list-packages`).
- **Firmware & flashing** — build RTOS firmware and flash images to targets
  (`ebuild firmware`, `ebuild flash`; `ebuild/firmware/`).
- **System images** — root filesystem, kernel, and disk-image assembly
  (`ebuild system`; `ebuild/system/`).
- **Project scaffolding** — generate projects and boards from templates
  (`ebuild new`, `ebuild generate-project`, `ebuild generate-board`,
  `ebuild generate-boot`).
- **Layers & recipes** — reusable board/OS composition under `layers/` and
  `ebuild/recipes/`.

## Pinned eCAD validation gate

Hardware-derived generation can be wrapped by `HardwareGenerationGate` so no
output callback runs until a product's immutable eCAD contract bundle has been
verified. A request pins the canonical eCAD repository, full 40-character Git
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

This is the authorization foundation for issue #156. Existing CLI generators
must not be described as contract-gated until each entry point has been routed
through this API and covered by a denial-before-mutation test.

## What's inside

| Path | Contents |
|------|----------|
| `ebuild/` | The Python package: `cli/`, `build/`, `core/`, `system/`, `firmware/`, `deps/`, `packages/`, `plugins/`, `eos_ai/` |
| `core/` | Native support components (e.g. `eboot/`) |
| `examples/` | `hello_world`, `linux_image`, `multi_target`, `rtos_firmware`, `cortex_r5_safety`, `eradar360`, `with_packages` |
| `ebuild/templates/` | Project templates used by `ebuild new` / `ebuild init` (shipped in the wheel) |
| `ebuild/recipes/`, `layers/` | Reusable build recipes and board/OS layers |
| `hardware/` | Board/hardware definitions |
| `sdk/` | SDK generation support |
| `tools/` | Helper scripts |
| `docs/` | Documentation (see [Documentation](#documentation)) |

## Install

`pyproject.toml` declares Python 3.8+ (`requires-python = ">=3.8"`). CI runs
the test suite on Python 3.11, 3.12 and 3.13 (Linux, macOS, Windows), so
older interpreters are accepted by pip but not tested.

```bash
pip install -e .        # from the repo root
# or:
./install.sh            # puts the 'ebuild' command on your PATH
./install.sh --check    # verify the installation
# Windows (cmd.exe):
install.bat
install.bat --check
```

Runtime dependencies (`click`, `pyyaml`, `ninja`, `jsonschema`) are installed
automatically. ebuild prefers a `ninja` binary on PATH and falls back to
`python -m ninja` (the pip `ninja` package) only when none is present.

To build C sources with the generated Ninja backend you also need a C
compiler (`gcc` by default; see `toolchain:` in the
[`build.yaml` reference](docs/build-yaml.md)).

Building a `static_library` target also invokes the Python interpreter that
runs ebuild at build time: the generated Ninja `ar_rule` runs a small helper
to recreate the archive so removed object members cannot linger.

## Usage

```bash
ebuild info             # show what ebuild parsed from build.yaml
ebuild build            # resolve and build (auto-detects the backend)
ebuild test             # run the project's tests
ebuild build -j 4       # build independent packages concurrently
ebuild clean            # remove build artifacts
ebuild --version
```

`-j/--jobs` controls how many **packages** are built at once. Dependency order
is always honoured — a package starts only once everything it depends on has
finished — so `-j` only overlaps packages that are genuinely independent of one
another. It defaults to `1`, which builds strictly in dependency order. Note
that each package's own build may already run parallel compile jobs, so a large
`-j` can oversubscribe the machine. See
[docs/dependency-management.md](docs/dependency-management.md#parallel-package-builds).

The project file format (targets, toolchain, packages, error messages) is
documented in the [`build.yaml` reference](docs/build-yaml.md).

### All commands

Every command accepts `--help`. Grouped by purpose (as of 3.0.1, from
`ebuild --help`):

| Purpose | Commands |
|---------|----------|
| Project setup | `new`, `init`, `doctor`, `setup` |
| Build and test | `info`, `configure`, `build`, `test`, `clean`, `pipeline`, `integration` |
| Packages | `add`, `install`, `list-packages`, `search`, `update-index` |
| Firmware and devices | `firmware`, `flash`, `monitor`, `package`, `package-deliverable` |
| Systems and SDKs | `system`, `sdk` |
| Simulation | `sim`, `qemu`, `platforms` |
| Hardware generation | `analyze`, `generate-board`, `generate-boot`, `generate-project`, `receipts validate` |
| AI models | `models`, `quantize`, `model` (`list`, `pin`, `register`, `show`, `verify`) |
| Repository cache | `repos` (`status`, `update`, `set-url`, `set-branch`, `link`, `unlink`) |

### `ebuild test` results

`ebuild test` reports the counts the underlying runner printed, and reports none
when it printed nothing recognisable — a number inferred from a zero exit status
is a guess presented as a measurement.

It also treats a run that executed **no tests** as a failure. `ctest` exits `0`
when it finds nothing to run, and a `CMakeLists.txt` with `enable_testing()` and
no `add_test()` still produces a `CTestTestfile.cmake` — so the runner is found,
ctest prints `No tests were found!!!`, and trusting the exit status would report
a green suite for a project with no tests at all.

Projects that declare `type: test` targets in `build.yaml` are built and run
directly (no ctest/cargo/meson). On Windows those binaries are named
`<target>.exe`, matching the Ninja edge, and `ebuild test` runs that path.
See [docs/cli-test.md](docs/cli-test.md) for runner detection and exit codes.

## Test

```bash
pip install -e ".[dev]"
pytest                  # configuration in pytest.ini
```

CI (`.github/workflows/ci.yml`) also runs `ruff`, `yamllint` and `mypy`, which
the `dev` extra does not install. See [CONTRIBUTING.md](CONTRIBUTING.md) for
the exact commands.

## Documentation

Guides live under `docs/`:

| Topic | Page |
|-------|------|
| First run, measured end to end | [docs/golden-path.md](docs/golden-path.md) |
| `build.yaml` format | [docs/build-yaml.md](docs/build-yaml.md) |
| Architecture | [docs/architecture.md](docs/architecture.md) |
| Repos, packages, parallel builds | [docs/dependency-management.md](docs/dependency-management.md) |
| `ebuild test` | [docs/cli-test.md](docs/cli-test.md) |
| Hardware analysis and generation | [docs/eos_ai_guide.md](docs/eos_ai_guide.md), [docs/ai-input-formats.md](docs/ai-input-formats.md) |
| Rust / Cargo projects | [docs/rust_cargo_guide.md](docs/rust_cargo_guide.md) |
| Adding a board | [docs/guides/adding_a_board.md](docs/guides/adding_a_board.md) |
| Plugins, profiles, recipes | [docs/guides/customization.md](docs/guides/customization.md) |

`mkdocs.yml` configures a MkDocs site over `docs/`, but no workflow in
`.github/workflows/` builds it. The Pages workflow (`deploy-pages.yml`)
publishes the static product page in `docs/site/` to
<https://embeddedos-org.github.io/ebuild/>.

## License

MIT — see [LICENSE](LICENSE).

Part of [embeddedos-org](https://github.com/embeddedos-org).
