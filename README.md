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
that lists the prerequisites (Python, a C compiler, and `ninja`), then builds
and runs the `examples/hello_world` C program end-to-end via `ebuild build`. A
troubleshooting appendix covers no-root / PEP 668 environments and building
without a system compiler.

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
| `docs/` | Documentation (published with MkDocs) |

## Install

The package metadata declares Python 3.8+; CI tests Python 3.11, 3.12 and 3.13
on Linux, macOS and Windows, so those are the versions known to work.

```bash
pip install -e .        # from the repo root, ideally inside a virtualenv
# or, to also put the 'ebuild' command on your PATH:
./install.sh            # Linux / macOS
install.bat             # Windows
```

`./install.sh --check` prints whether `ebuild` is on your PATH and its version.
It exits `0` either way, so read its output rather than relying on the exit
status. On Windows, `install.bat --check` is currently unreliable: it can print
`[OK] ebuild found` when `ebuild` is not on PATH. On every platform,
`ebuild --version` is the dependable check.

Runtime dependencies (`click`, `pyyaml`, `ninja`, `jsonschema`) are installed
automatically. ebuild prefers a `ninja` binary on PATH and falls back to
`python -m ninja` (the pip `ninja` package) if none is present, so either is
enough.

Building a `static_library` target also invokes the Python interpreter that
runs ebuild at build time: the generated Ninja `ar_rule` runs a small helper to
recreate the archive so removed object members cannot linger.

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

### All commands

Every top-level command, grouped by task. `ebuild <command> --help` shows each
one's options.

| Task | Commands |
|------|----------|
| Build | `build`, `configure`, `clean`, `test`, `info`, `doctor` |
| Packages | `add`, `install`, `list-packages`, `search`, `update-index` |
| New projects | `new`, `init`, `generate-project`, `generate-board`, `generate-boot`, `analyze` |
| Firmware & devices | `firmware`, `flash`, `monitor`, `package` (`.efw` image), `package-deliverable` (ZIP) |
| Linux systems & SDKs | `system`, `sdk`, `pipeline` |
| Simulation | `sim`, `qemu`, `platforms list` |
| EoS repositories | `setup`, `integration`, `repos` (`status`, `update`, `set-url`, `set-branch`, `link`, `unlink`) |
| AI models | `models`, `model` (`list`, `pin`, `register`, `show`, `verify`), `quantize` |
| Hardware validation | `receipts validate` |

### How `ebuild test` reports results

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
`<target>.exe`, matching the Ninja edge; `ebuild test` now asks ninja for that
path rather than the unsuffixed name.

If no runner is found at all, `ebuild test` prints what it looks for (pytest,
ctest, `make test`, `cargo test`, `meson test`) and exits non-zero.

## Test

```bash
pip install -e ".[dev]"   # pytest, pytest-cov, flake8
pip install ruff          # the linter CI runs; not part of the dev extra
ruff check .
python -m pytest tests/   # configuration in pytest.ini
```

These are CI's main lint and test steps. CI also runs `yamllint .` and a `mypy`
type check; see `.github/workflows/ci.yml` for the exact commands. Some tests skip when a
host tool they need (a C compiler, `ar`, QEMU, ...) is missing; pytest reports
them as skipped, not passed. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
full pre-PR checklist, including the C/CMake tests.

## Documentation

Docs live under `docs/` and are published with MkDocs (`mkdocs.yml`):
<https://embeddedos-org.github.io/ebuild/>.

## License

MIT — see [LICENSE](LICENSE).

Part of [embeddedos-org](https://github.com/embeddedos-org).
