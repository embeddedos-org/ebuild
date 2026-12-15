# ebuild: Dependency graph

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

## Build and runtime dependencies

### Python package

| Dependency | Kind | Version constraint | Where pinned |
| --- | --- | --- | --- |
| Python | Interpreter | `>=3.8` | `pyproject.toml` `requires-python` (see the version table below for disagreements) |
| click | Runtime | `>=8.0` | `pyproject.toml` |
| pyyaml | Runtime | `>=6.0` | `pyproject.toml` |
| ninja (PyPI) | Runtime, fallback when no `ninja` binary is on PATH | `>=1.11` | `pyproject.toml`; lookup in `ebuild/build/dispatch.py` (`ninja_command`) |
| jsonschema | Runtime, used by `HardwareReceiptVerifier` | `>=4.18,<5` | `pyproject.toml`; `ebuild/eos_ai/hardware_verifier.py` |
| setuptools, wheel | Build backend | `setuptools>=68.0` | `pyproject.toml` `[build-system]` |
| pytest, pytest-cov, flake8 | Development extra `dev` | `>=7.0`, `>=4.0`, `>=6.0` | `pyproject.toml` |
| pytest-benchmark, mypy, ruff, yamllint | CI only | No version constraint | `ci.yml` job `test`, step "Install dependencies" |
| pyserial | Optional, `ebuild monitor` | Not declared | Imported in `ebuild/cli/commands.py` (`monitor`) |

There is no Python lock file. Constraints are lower bounds or ranges.

### Native tools (invoked, not installed)

| Tool | Used by | Version source |
| --- | --- | --- |
| C compiler (gcc, clang, cross gcc) | Ninja backend, package builder, `sim` | Host; `docs/compatibility.md` lists tested versions; `ebuild/build/toolchain.py` `PREDEFINED_TOOLCHAINS` |
| CMake, Make, Meson, Cargo, Kbuild | `ebuild/build/dispatch.py` | Host; `docs/compatibility.md` gives CMake 3.20 minimum |
| west (Zephyr) | `ebuild/firmware/firmware.py` | Host |
| QEMU (`qemu-system-arm` and others) | `sim`, `qemu` | Host; machine names in the eos `sim` target spec read by `ebuild/cli/golden_path.py` |
| arm-none-eabi-gcc | `sim` | Host |
| openocd, pyocd, nrfjprog, esptool, st-flash | `ebuild/firmware/flash.py` | Host |
| efwtool (eFirmware) | `ebuild/build/firmware_image.py` | Built from an eFirmware checkout |
| EoSim (`eosim` package) | `platforms list`; CI `eosim-sanity.yml` | `EOSIM_REF` in `.github/workflows/eosim-sanity.yml` |

### Version metadata today

| Source | Python floor | Package version |
| --- | --- | --- |
| `pyproject.toml` | `>=3.8` | 3.0.1 |
| `README.md` "Install" | 3.8+ | 3.0.1 ("Status") |
| `docs/compatibility.md` | 3.9 minimum; 3.8 "Not supported" | n/a |
| `ci.yml` job `test` | 3.11, 3.12, 3.13 | n/a |
| `release.yml` job `cibuildwheel` | `CIBW_BUILD` cp310 to cp312 | Tag |
| `CITATION.cff` | n/a | 3.0.0 |
| `CMakeLists.txt` `project(EoS-Platform VERSION ...)` | n/a | 0.1.0 |
| `SECURITY.md` "Supported Versions" | n/a | 0.1.x |

## Organisation repositories consumed and consuming

| Repository | Direction | Mechanism at d30ae52 | Contract or item |
| --- | --- | --- | --- |
| eos | Consumed | Vendored snapshot `core/eos` pinned to `dc13c59d89f228c501c2399bcab76b5244426af5` in `core/UPSTREAM.yaml`; `ebuild setup` also clones `https://github.com/embeddedos-org/eos.git` branch `master` into `~/.ebuild/repos/` (`ebuild/deps/__init__.py`) | EB:B01, eos ADR-019 (Proposed), EB:B12 |
| eBoot | Consumed | Vendored `core/eboot` pinned to `39b09253450b3789b66f64ff0465b03b7910295d`; clone of branch `master` | EB:B01, EC15, EC16 |
| eFirmware | Consumed | Default clone URL in `ebuild/deps/__init__.py`; `efwtool` for `.efw` | EC16, EI21 |
| eAI, eNI, eIPC, eApps (eosuite) | Consumed | Component trees `layers/eai`, `layers/eni`, `layers/eipc`, `layers/eosuite`, optional in `CMakeLists.txt` (`EOS_WITH_*`); no pin | EB:B01 |
| ePhysicalAI-PCB-Hardware-Designs | Consumed | Receipt, bundle and schema identifiers in `ebuild/eos_ai/hardware_contract.py` (`ECAD_REPOSITORY`, schema URIs) | EC03, EB:B02a, EB:B02b, EI03 |
| EoSim | Consumed (optional) | `platforms list` imports `eosim`; CI installs it at `EOSIM_REF` | EB:B11, EI04, EI22 |
| embeddedos-stack | Not consumed today | No `stack.lock` reader | EC07, EC08, EB:B03 |
| `.github` | Consumed (CI) | `linked-issue.yml` calls `embeddedos-org/.github/.github/workflows/linked-issue-policy.yml` at a pinned commit | EI06, EB:B13 |
| EoStudio | Consuming | EoStudio `ebuild_backend.py` calls the ebuild CLI | EC13, EI07, EI21 |
| embeddedos-org.github.io | Consuming | Portal pages (EB:B06 co-owner) | EB:B06 |

## Dependency diagram

```mermaid
flowchart LR
  subgraph PY["Python runtime"]
    click["click >=8.0"]
    pyyaml["pyyaml >=6.0"]
    ninja["ninja >=1.11"]
    jsonschema["jsonschema >=4.18,<5"]
  end
  subgraph ORG["Organisation repositories"]
    eos["eos: core/eos pinned dc13c59"]
    eboot["eBoot: core/eboot pinned 39b0925"]
    layers["layers/eai, eni, eipc, eosuite: no pin"]
    hwrepo["ePhysicalAI-PCB-Hardware-Designs (EC03)"]
    efw["eFirmware: efwtool"]
    eosim["EoSim (optional)"]
    stack["embeddedos-stack (EC08, target)"]
  end
  ebuild["ebuild"]
  studio["EoStudio"]
  click --> ebuild
  pyyaml --> ebuild
  ninja --> ebuild
  jsonschema --> ebuild
  eos --> ebuild
  eboot --> ebuild
  layers --> ebuild
  hwrepo --> ebuild
  efw --> ebuild
  eosim -.-> ebuild
  stack -.->|"target"| ebuild
  ebuild --> studio
```

## Licence notes

- ebuild is MIT (`LICENSE`, `pyproject.toml`); `NOTICE` lists third-party components; `.reuse/dep5` holds REUSE metadata.
- Each vendored tree carries its own MIT licence file: `core/eos/LICENSE`, `core/eboot/LICENSE`, `layers/eai/LICENSE`, `layers/eni/LICENSE`, `layers/eipc/LICENSE`, `layers/eosuite/LICENSE`.
- Shipped recipes (`ebuild/recipes/`) download third-party sources at build time; each of the ten recipes carries a `license:` field (MIT, BSD-3-Clause, Apache-2.0, zlib). EB:B06 asks for licence fields in registry records and EB:B17 for licence checks on user-installed vendor tooling.
- Licensed vendor SDKs and tools are never downloaded without explicit consent (end-to-end flow stage 4, "Do not").

## Current state

- Python runtime dependencies are four packages with lower-bound or range constraints; there is no lock file for them.
- eos and eBoot are vendored copies with provenance pins and a ratchet drift guard (`core/UPSTREAM.yaml`, `scripts/check_vendor_drift.py`, `.github/workflows/vendor-drift.yml`). The organisation design records the pins as 228 and 244 commits behind upstream ([architecture.md §2](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#2-repository-and-artifact-ownership)); this file does not re-measure that.
- `layers/*` has no pin and no guard.
- `ebuild setup` and `ebuild repos` track branches (`master`) by default, and `ebuild repos` subcommands let the user switch a cached repository to another branch or a local checkout (`ebuild/cli/commands.py`, `ebuild/deps/__init__.py` `DEFAULT_CONFIG`).
- Version metadata disagrees across eight sources (table above).

## Target state (v10.2.1)

- **EB:B01.** Python floor and version metadata aligned with the tested floor, or CI legs added for the declared floor; builds use the pinned component revision unless the user sets an explicit, recorded override; component URLs come from one pin source; vendored eos and eBoot follow eos ADR-019 through the eos ADR-017 mechanism; `layers/*` get provenance pins and the same drift guard; drift driven to 0.
- **EB:B03.** One project lock, referencing the `stack.lock` digest (EC08); `integration`, `setup` and `repos set-branch` become stack-lock consumers or are deprecated.
- **EB:B13.** Hashed lock files; every action reference pinned by full commit SHA.
- **EC07.** Component release record with one version source (EI06).

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| Python floor disagrees: `>=3.8` (pyproject, README), 3.9 (compatibility.md), 3.11-3.13 (CI), cp310-cp312 (release wheels) | `pyproject.toml`, `README.md`, `docs/compatibility.md`, `.github/workflows/ci.yml`, `.github/workflows/release.yml` | EB:B01 ([ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556)) |
| Package version disagrees: 3.0.1 (pyproject), 3.0.0 (CITATION), 0.1.0 (CMake project, `sbom.json`), 0.1.x (SECURITY.md) | `pyproject.toml`, `CITATION.cff`, `CMakeLists.txt`, `sbom.json`, `SECURITY.md` | EB:B01 |
| Default repository cache tracks branch `master`, not a pinned commit | `ebuild/deps/__init__.py` `DEFAULT_CONFIG` | EB:B01 |
| `layers/*` has no provenance pin or drift guard | `core/UPSTREAM.yaml` lists only `core/eos` and `core/eboot` | EB:B01 |
| No hashed Python lock file | No lock file at the repository root; `pyproject.toml` ranges only | EB:B13 ([ebuild#563](https://github.com/embeddedos-org/ebuild/issues/563)) |
| `pyserial`, used by `ebuild monitor`, is not a declared dependency or extra | `pyproject.toml`; `ebuild/cli/commands.py` `monitor` | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| Stack locks are not consumed | No `stack.lock` reader in `ebuild/` | EB:B03 ([ebuild#558](https://github.com/embeddedos-org/ebuild/issues/558)) |
