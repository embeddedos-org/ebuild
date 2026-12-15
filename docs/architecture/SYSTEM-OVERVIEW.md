# ebuild: System overview

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

## Purpose and scope

ebuild is the EoS build tool for embedded projects. It is a Python package (`pyproject.toml`: distribution `embeddedos-ebuild`, version 3.0.1, import package `ebuild`, console script `ebuild`) that:

- reads a project description in `build.yaml` (`ebuild/core/config.py`) and system settings in `eos.yaml` (`ebuild/cli/commands.py`, `ebuild/cli/golden_path.py`);
- resolves a target dependency graph and either generates a Ninja build (`ebuild/build/ninja_backend.py`) or dispatches to CMake, Make, Meson, Cargo or Kbuild (`ebuild/build/dispatch.py`);
- resolves, fetches and builds C package recipes with a lock file (`ebuild/packages/`, `ebuild/recipes/`);
- builds RTOS firmware through native tools such as `west build` (`ebuild/firmware/firmware.py`) and Linux root filesystems, kernels and images (`ebuild/system/`);
- scaffolds projects from templates (`ebuild/templates/`) and generates board, boot and SDK configuration from hardware descriptions (`ebuild/eos_ai/`, `ebuild/sdk_generator.py`);
- runs a QEMU stand-in simulation (`ebuild/cli/golden_path.py`) and project test runners (`ebuild test` in `ebuild/cli/commands.py`);
- verifies pinned hardware validation receipts on the consumer side of contract EC03 (`ebuild/eos_ai/hardware_gate.py`, `ebuild/eos_ai/hardware_verifier.py`, `ebuild/validation/receipts.py`).

The repository also carries vendored snapshots of eos and eBoot under `core/` (pinned in `core/UPSTREAM.yaml`), component trees under `layers/` (`eai`, `eni`, `eipc`, `eosuite`), a top-level `CMakeLists.txt` that builds them, examples (`examples/`), a header-only SDK (`sdk/`) and documentation (`docs/`, `mkdocs.yml`).

The organisation design gives ebuild the authoritative responsibility for the CLI, project and build plan, adapter SDK, runner, graph, local resolver, cache, artifact collection and orchestration ([architecture.md §2](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#2-repository-and-artifact-ownership)).

## Out of scope

Per the organisation ownership table, ebuild does not own:

- the core OS (eos), boot authority (eBoot) or image format (eBoot and eFirmware, EC15 and EC16);
- canonical CAD and hardware facts or V0-V4 evidence production (ePhysicalAI-PCB-Hardware-Designs, ADR-205, ADR-206);
- runtime workflow scheduling (eFlow);
- release-key custody or release signing authority (ADR-205: "never ebuild itself");
- simulation receipts as evidence (EoSim, EC06);
- a second native compiler or build engine (ADR-201 decision 4).

Functions that ebuild carries today but that the design assigns elsewhere are recorded under EI21: `integration` and `repos` (embeddedos-stack), `model` and `quantize` (eAI), `flash` and `monitor`, and `system`.

## Context diagram

```mermaid
flowchart TB
  dev["Developer workstation"]
  ci["GitHub Actions lanes"]
  studio["EoStudio (calls the ebuild CLI)"]
  subgraph EB["ebuild (zone Z5, engineering)"]
    cli["ebuild CLI: 35 commands"]
    gate["HardwareGenerationGate (EC03 consumer)"]
    vend["Vendored core/eos, core/eboot, layers/*"]
  end
  hw["ePhysicalAI-PCB-Hardware-Designs: V0-V4 receipts"]
  eos["eos and eBoot upstream repositories"]
  efw["eFirmware: efwtool"]
  eosim["EoSim: platform registry"]
  stack["embeddedos-stack: stack.lock (EC08)"]
  native["Native tools: gcc, CMake, Make, Meson, Cargo, west, QEMU, flash tools"]
  net["Package archives and optional LLM endpoint"]
  dev --> cli
  ci --> cli
  studio --> cli
  hw -->|"receipt and bundle"| gate
  eos -->|"ebuild setup clones; vendored copies pinned"| vend
  cli --> native
  cli -->|"ebuild package"| efw
  cli -->|"ebuild platforms list"| eosim
  cli --> net
  stack -.->|"target only (EB:B03)"| cli
```

## Deployment or build targets

| Target | What it is | Evidence at d30ae52 |
| --- | --- | --- |
| Python package | Pure-Python wheel and sdist `embeddedos-ebuild` | `pyproject.toml`; `ci.yml` job `build`; `release.yml` jobs `cibuildwheel` and `pypi` |
| PyPI publication | Trusted publishing from `release.yml` | Not on PyPI: `https://pypi.org/pypi/embeddedos-ebuild/json` returns 404 (checked 2026-12-15); EBUILD-002 |
| Host operating systems | Linux, macOS and Windows runners | `ci.yml` job `test` matrix: ubuntu-22.04, macos-latest, windows-2022 with Python 3.11, 3.12, 3.13 |
| Container | Python 3.12 slim image with gcc, make, git | `Dockerfile` (not built by any workflow at d30ae52) |
| Installer scripts | Put `ebuild` on PATH | `install.sh`, `install.bat` |
| Cross-compiled C core | Static libraries for aarch64, arm, riscv64 from the top-level CMake build | `release.yml` job `cross-compile` |
| Documentation site | MkDocs site and product page | `mkdocs.yml`, `docs/site/`, `.github/workflows/deploy-pages.yml` |

## Current state

- ebuild is a single Python host application with 35 top-level commands and groups; the command set is registered in `ebuild/cli/commands.py`, with `integration`, `qemu`, `sdk`, `package-deliverable` and `models` added from `ebuild/cli/integration.py` and `init`, `sim` and `platforms` from `ebuild/cli/golden_path.py`.
- The README status table (`README.md`, "Status") states area by area what is implemented and what is not verified end to end: RTOS firmware paths are tested with a stubbed `subprocess.run`; `ebuild sim` runs on a QEMU Cortex-M3 stand-in, not EoSim; `ebuild quantize` has no backends and exits 2; Buildroot has no implementation.
- The hardware gate exists as a library and a `receipts validate` command; the README states that existing generators "must not be described as contract-gated" until each entry point is routed through it (`README.md`, "Pinned ePhysicalAI-PCB-Hardware-Designs validation gate").
- Audited maturity: Beta (adoption map).

## Target state (v10.2.1)

- ebuild implements the seven engineering planes EP0 to EP6 as logical modules around the existing code, stays a modular Python host application and adds no second build engine (ADR-201).
- Two entry journeys (ADR-204): Journey A imports an existing native project read-only (`detect`, `import --dry-run/--apply`, `plan --json`, `doctor --target`, EB:B04); Journey B reaches protected generation only through `HardwareGenerationGate` with rights and scope admission (EB:B02a, EB:B02b, EI03).
- Native tools are reached through a versioned `BackendAdapter` interface (EB:B05), with `ebuild/firmware/firmware.py` named the authoritative Zephyr adapter.
- Builds use pinned component revisions by default, from one pin source, with one project lock that references the composer `stack.lock` by digest (EB:B01, EB:B03, ADR-202, EC08).
- The independent tool release lane publishes one green, tag-equals-version release from an allowlisted `release.yml` (EI06), and the external pilots follow (EI11a, EB:B14).

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| Package is not published on PyPI | PyPI JSON API returns 404 for `embeddedos-ebuild`; `release.yml` job `pypi` | EI06 ([ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569)) |
| `pyproject.toml` description names Buildroot, Zephyr, FreeRTOS and NuttX support; `README.md` states Buildroot has no implementation and RTOS paths are not verified end to end | `pyproject.toml` `description`; `README.md` "Status" table | EI16 ([.github#57](https://github.com/embeddedos-org/.github/issues/57)) |
| Functions overlapping other owners (`integration`, `repos`, `model`, `quantize`, `flash`, `monitor`, `system`) are not yet recorded as moved or retained | `ebuild/cli/commands.py`, `ebuild/cli/integration.py`; EI21 acceptance criteria | EI21 ([eOffice#140](https://github.com/embeddedos-org/eOffice/issues/140)) |
| `Dockerfile` is not built or tested by any workflow | `rg -l Dockerfile .github/workflows` returns nothing at d30ae52 | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
