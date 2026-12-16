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
| jsonschema | Runtime, used by `HardwareReceiptVerifier` (`Draft7Validator`) | `>=4.18,<5` | `pyproject.toml`; `ebuild/eos_ai/hardware_verifier.py` |
| setuptools, wheel | Build backend | `setuptools>=68.0` | `pyproject.toml` `[build-system]` |
| pytest, pytest-cov, flake8 | Development extra `dev` | `>=7.0`, `>=4.0`, `>=6.0` | `pyproject.toml` |
| pytest-benchmark, mypy, ruff, yamllint | CI only | No version constraint | `ci.yml` job `test`, step "Install dependencies" |
| cibuildwheel | Release only | `==2.21.3` | `release.yml` job `cibuildwheel` |
| build | Release only | No version constraint | `release.yml` jobs `cibuildwheel`, `pypi`, `release` |
| pyserial | Optional, `ebuild monitor` | Not declared | Imported in `ebuild/cli/commands.py` (`monitor`, `_serial_ports`) |

There is no Python lock file. Constraints are lower bounds or ranges.

### Shipped package recipes

Each recipe pins one upstream release by URL and SHA-256 (`ebuild/recipes/*.yaml`); `tests/unit/test_shipped_recipes.py` checks them.

| Recipe | Version | Licence field | Build system |
| --- | --- | --- | --- |
| cjson | 1.7.18 | MIT | cmake |
| freertos | 11.1.0 | MIT | cmake |
| littlefs | 2.9.3 | BSD-3-Clause | make |
| lvgl | 9.2.2 | MIT | cmake |
| lwip | 2.2.0 | BSD-3-Clause | cmake |
| mbedtls | 3.6.0 | Apache-2.0 | cmake |
| nanopb | 0.4.9.1 | zlib | cmake |
| tinyusb | 0.18.0 | MIT | cmake |
| unity | 2.6.1 | MIT | cmake |
| zlib | 1.3.1 | Zlib | cmake |

### Native tools (invoked, not installed)

| Tool | Used by | Version source |
| --- | --- | --- |
| C compiler (gcc, clang, cross gcc) | Ninja backend, package builder, `sim` | Host; `docs/compatibility.md` lists tested versions (`arm-none-eabi-gcc` 12.3, 13.2, 14.1 and others); `ebuild/build/toolchain.py` |
| CMake, Make, Meson, Cargo, Kbuild | `ebuild/build/dispatch.py` | Host; `docs/compatibility.md` gives minimums CMake 3.20, Make 4.0, Ninja 1.11, Meson 0.60, Cargo 1.70; the top-level `CMakeLists.txt` requires 3.16. None is checked at run time except presence (`ebuild/system/doctor.py`) |
| west (Zephyr) | `ebuild/firmware/firmware.py` | Host; not pinned |
| QEMU (`qemu-system-arm`, `qemu-system-x86_64`, `qemu-system-aarch64`, `qemu-system-riscv64`), `qemu-img` | `sim`, `qemu`, `system --format qcow2` | Host; machine names in the eos `sim.yaml` spec (`ebuild/cli/golden_path.py`) and `QEMU_ARCHS` (`ebuild/cli/integration.py`) |
| arm-none-eabi-gcc | `sim` | Host |
| openocd, pyocd, nrfjprog, esptool, st-flash | `ebuild/firmware/flash.py` | Host |
| efwtool (eFirmware) | `ebuild/build/firmware_image.py` | Built from an eFirmware checkout on branch `master` (`ebuild/deps/__init__.py`) |
| binutils `size` | `ebuild/build/footprint.py`, `doctor` | Host |
| EoSim (`embeddedos-eosim` package) | `platforms list`; CI `eosim-sanity.yml` | `EOSIM_REF: "v3.0.2"` (a tag) in `.github/workflows/eosim-sanity.yml` |
| pandoc, Eisvogel template | `book-build.yml` | `PANDOC_VERSION: "3.6.1"`, `EISVOGEL_VERSION: "3.4.0"` |
| manim, edge-tts, mutagen | `video-build.yml` | `manim==0.18.1`; others unpinned |

### CI actions

Action references with a full commit SHA, from the workflow files at d30ae52 (version from the trailing comment):

| Action | Version comment | Workflows |
| --- | --- | --- |
| `actions/checkout@3d3c42e5…` | v7.0.1 | `ci.yml`, `release.yml`, `nightly.yml`, `vendor-drift.yml`, `codeql.yml`, `weekly.yml`, `simulation-test.yml`, `sync-release-branch.yml`, `deploy-pages.yml`, `video-build.yml` |
| `actions/checkout@11d5960a…` | v4 | `scorecard.yml` |
| `actions/setup-python@5fda3b95…` | v7.0.0 | `ci.yml`, `release.yml`, `nightly.yml`, `vendor-drift.yml`, `codeql.yml`, `weekly.yml`, `simulation-test.yml`, `video-build.yml` |
| `actions/upload-artifact@043fb46d…` | v7.0.1 | `ci.yml`, `release.yml`, `video-build.yml` |
| `actions/download-artifact@3e5f45b2…` | v8.0.1 | `release.yml` |
| `softprops/action-gh-release@efb35369…` | v3.0.3 | `ci.yml`, `release.yml`, `video-build.yml` |
| `codecov/codecov-action@303a32d7…` | v7.1.1 | `ci.yml` |
| `github/codeql-action/{init,autobuild,analyze}@b96794f0…` | v4.38.0 | `codeql.yml` |
| `github/codeql-action/upload-sarif@faaca9a8…` | v3 | `scorecard.yml` |
| `ossf/scorecard-action@4eaacf05…` | v2.4.3 | `scorecard.yml` |
| `actions/configure-pages@45bfe019…`, `upload-pages-artifact@fc324d35…`, `deploy-pages@368f8252…` | v6.0.0, v5.0.0, v5.0.1 | `deploy-pages.yml` |
| `embeddedos-org/.github/.github/workflows/linked-issue-policy.yml@9c70a244…` | Organisation reusable workflow | `linked-issue.yml` |

EB:B13 requires every action reference in every workflow to be pinned by full commit SHA.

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
| `sdk/include/eos_sdk.h` | n/a | SDK 0.1 (`EOS_SDK_VERSION_MAJOR`, `EOS_SDK_VERSION_MINOR`) |
| `sbom.json` | n/a | 0.1.0 for every component |

## Vendored components

| Path | Upstream | Pin | Language and build | Guard |
| --- | --- | --- | --- | --- |
| `core/eos` | `https://github.com/embeddedos-org/eos.git` | `dc13c59d89f228c501c2399bcab76b5244426af5`, `baseline_drift: 41` | C, CMake | `scripts/check_vendor_drift.py` in `vendor-drift.yml` |
| `core/eboot` | `https://github.com/embeddedos-org/eBoot.git` | `39b09253450b3789b66f64ff0465b03b7910295d`, `baseline_drift: 46` | C, CMake | As above |
| `layers/eai` | eAI | None | C, CMake (`EOS_WITH_EAI`) | None |
| `layers/eni` | eNI | None | C, CMake (`EOS_WITH_ENI`) | None |
| `layers/eipc` | eIPC | None | Go with a C SDK in `sdk/c` (`EOS_WITH_EIPC`) | None |
| `layers/eosuite` | eApps (eosuite) | None | C and Python GUI (`EOS_WITH_EOSUITE`) | None |

## Organisation repositories consumed and consuming

| Repository | Direction | Mechanism at d30ae52 | Contract or item |
| --- | --- | --- | --- |
| eos | Consumed | Vendored snapshot `core/eos` (above); `ebuild setup` also clones `https://github.com/embeddedos-org/eos.git` branch `master` into `~/.ebuild/repos/` (`ebuild/deps/__init__.py`); `ebuild sim` reads `sim/<target>/sim.yaml` from that checkout | EB:B01, eos ADR-019 (Proposed), EB:B12; sim spec not in the contract index |
| eBoot | Consumed | Vendored `core/eboot`; clone of branch `master`; eBoot board directories resolved by `ebuild/sdk_generator.py` | EB:B01, EC15, EC16 |
| eFirmware | Consumed | Default clone URL in `ebuild/deps/__init__.py`; `efwtool` for `.efw` | EC16, EI21 |
| eAI, eNI, eIPC, eApps (eosuite) | Consumed | Component trees under `layers/`, optional in `CMakeLists.txt`; `SOURCE_REPOS` in `ebuild/deliverable_packager.py`; `REPOS` in `ebuild/cli/integration.py` | EB:B01 |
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
    eos["eos: core/eos pinned dc13c59; clone of master"]
    eboot["eBoot: core/eboot pinned 39b0925; clone of master"]
    layers["layers/eai, eni, eipc, eosuite: no pin"]
    hwrepo["ePhysicalAI-PCB-Hardware-Designs (EC03)"]
    efw["eFirmware: efwtool"]
    eosim["EoSim v3.0.2 in CI (optional)"]
    stack["embeddedos-stack (EC08, target)"]
    gh[".github linked-issue policy"]
  end
  subgraph NATIVE["Host tools, not pinned"]
    tools["CMake, Make, Meson, Cargo, west, QEMU, flash tools"]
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
  gh --> ebuild
  tools --> ebuild
  ebuild --> studio
```

## Licence notes

- ebuild is MIT (`LICENSE`, `pyproject.toml`); `NOTICE` lists third-party components; `.reuse/dep5` holds REUSE metadata; `sdk/` carries its own `LICENSE`, `NOTICE` and `.reuse/dep5`.
- Each vendored tree carries its own MIT licence file: `core/eos/LICENSE`, `core/eboot/LICENSE`, `layers/eai/LICENSE`, `layers/eni/LICENSE`, `layers/eipc/LICENSE`, `layers/eosuite/LICENSE`.
- Shipped recipes (`ebuild/recipes/`) download third-party sources at build time; each of the ten recipes carries a `license:` field (table above). EB:B06 asks for licence fields in registry records and EB:B17 for licence checks on user-installed vendor tooling; register K05 asks for an artifact rights inventory, which does not exist.
- Licensed vendor SDKs and tools are never downloaded without explicit consent (end-to-end flow stage 4, "Do not").

## Current state

- Python runtime dependencies are four packages with lower-bound or range constraints; there is no lock file for them.
- eos and eBoot are vendored copies with provenance pins and a ratchet drift guard (`core/UPSTREAM.yaml`, `scripts/check_vendor_drift.py`, `.github/workflows/vendor-drift.yml`). The organisation design records the pins as 228 and 244 commits behind upstream ([architecture.md §2](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#2-repository-and-artifact-ownership)); this file does not re-measure that.
- `layers/*` has no pin and no guard.
- `ebuild setup` and `ebuild repos` track branches (`master`) by default, and `ebuild repos` subcommands let the user switch a cached repository to another branch or a local checkout (`ebuild/cli/commands.py`, `ebuild/deps/__init__.py` `DEFAULT_CONFIG`). Both `DepsManager.get_repo_path` and `CMakeLists.txt` prefer sibling or cached checkouts over the pinned `core/` copy.
- Native tools are taken from the host; their versions are documented in `docs/compatibility.md` but not recorded per build.
- Version metadata disagrees across ten sources (table above).

## Target state (v10.2.1)

- **EB:B01.** Python floor and version metadata aligned with the tested floor, or CI legs added for the declared floor; builds use the pinned component revision unless the user sets an explicit, recorded override; component URLs come from one pin source; vendored eos and eBoot follow eos ADR-019 through the eos ADR-017 mechanism; `layers/*` get provenance pins and the same drift guard; drift driven to 0.
- **EB:B03.** One project lock, referencing the `stack.lock` digest (EC08); `integration`, `setup` and `repos set-branch` become stack-lock consumers or are deprecated.
- **EB:B07.** The action key binds tool, lock, source and environment digests, so host tool versions become part of the recorded inputs.
- **EB:B13.** Hashed lock files; every action reference pinned by full commit SHA.
- **EC07.** Component release record with one version source (EI06, EI35 pattern).

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| Python floor disagrees: `>=3.8` (pyproject, README), 3.9 (compatibility.md), 3.11-3.13 (CI), cp310-cp312 (release wheels) | `pyproject.toml`, `README.md`, `docs/compatibility.md`, `.github/workflows/ci.yml`, `.github/workflows/release.yml` | EB:B01 ([ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556)) |
| Package version disagrees: 3.0.1 (pyproject), 3.0.0 (CITATION), 0.1.0 (CMake project, `sbom.json`), 0.1.x (SECURITY.md) | `pyproject.toml`, `CITATION.cff`, `CMakeLists.txt`, `sbom.json`, `SECURITY.md` | EB:B01 |
| Default repository cache tracks branch `master`, not a pinned commit | `ebuild/deps/__init__.py` `DEFAULT_CONFIG` | EB:B01 |
| The pinned vendored copy is the last resolution choice in both `DepsManager.get_repo_path` and `CMakeLists.txt` | `ebuild/deps/manager.py`; `CMakeLists.txt` | EB:B01 |
| `layers/*` has no provenance pin or drift guard | `core/UPSTREAM.yaml` lists only `core/eos` and `core/eboot` | EB:B01 |
| No hashed Python lock file | No lock file at the repository root; `pyproject.toml` ranges only | EB:B13 ([ebuild#563](https://github.com/embeddedos-org/ebuild/issues/563)) |
| `pyserial`, used by `ebuild monitor`, is not a declared dependency or extra | `pyproject.toml`; `ebuild/cli/commands.py` `monitor` | [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) |
| Stack locks are not consumed | No `stack.lock` reader in `ebuild/` | EB:B03 ([ebuild#558](https://github.com/embeddedos-org/ebuild/issues/558)) |
| EoSim is referenced in CI by tag (`v3.0.2`), while architecture.md §3.3 treats a tag as a discovery alias and asks for full commit identity | `.github/workflows/eosim-sanity.yml` `EOSIM_REF` | EB:B01 |
| Host tool versions are not recorded per build | `ebuild/system/doctor.py` checks presence; no build record | EB:B07 ([ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562)) |
