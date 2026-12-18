# EoS Integration

ebuild is the build tool for the rest of EmbeddedOS: it finds the EoS and eBoot sources, builds the components together, and generates their configuration.

```mermaid
flowchart TB
  EB["ebuild"] -->|"setup · repos"| C["~/.ebuild/repos/<br/>eos · eboot"]
  EB -->|"analyze · generate-*"| CFG["board.yaml · boot.yaml<br/>eos_product_config.h<br/>eboot_flash_layout.h"]
  EB -->|"integration"| ALL["eos · eboot · eni · eai · eipc"]
  EB -->|"package"| EFW["eFirmware .efw"]
  EB -->|"platforms"| SIM["EoSim registry"]
  CFG --> EOS["EoS"]
  CFG --> BOOT["eBoot"]
```

## Get the sources

```bash
ebuild setup
ebuild repos status
```

`setup` clones both repositories into a shared cache, from their `master` branches. Defaults:

| Repository | Default URL | Cache |
|---|---|---|
| eos | `https://github.com/embeddedos-org/eos.git` | `~/.ebuild/repos/eos` |
| eboot | `https://github.com/embeddedos-org/eBoot.git` | `~/.ebuild/repos/eboot` |

Variations:

```bash
ebuild setup --eos-url https://github.com/myfork/eos.git    # a fork
ebuild setup --eboot-branch v0.2.0                          # a tag or branch
ebuild setup --eos-path ~/src/eos                           # link a local checkout, no clone
```

## How a repository is found

First match wins:

| Priority | Source | Example |
|---|---|---|
| 1 | Command-line flag, where a command has one | `--eos-repo /path/to/eos` |
| 2 | Environment variable | `EBUILD_EOS_PATH=/path/to/eos` |
| 3 | Config override | `repos.eos.path` in `~/.ebuild/config.yaml` |
| 4 | Cached clone | `~/.ebuild/repos/eos/` |
| 5 | Sibling directory | `../eos/` |
| 6 | Embedded `core/` | `core/eos/` (deprecated; prints a warning) |

| Variable | Meaning |
|---|---|
| `EBUILD_EOS_PATH` | Path to an EoS checkout |
| `EBUILD_EBOOT_PATH` | Path to an eBoot checkout |
| `EBUILD_REPOS_DIR` | Cache directory, default `~/.ebuild/repos` |

## Manage cached repositories

```bash
ebuild repos status
ebuild repos update              # pull all
ebuild repos update eos          # pull one
ebuild repos set-url eos https://github.com/myfork/eos.git
ebuild repos set-branch eboot v0.3.0
ebuild repos link eos ~/src/eos  # use a local checkout
ebuild repos unlink eos          # back to the cache
```

Settings persist in `~/.ebuild/config.yaml`:

```yaml
repos:
  eos:
    url: "https://github.com/embeddedos-org/eos.git"
    branch: "master"
    path: null          # null = use the cache
  eboot:
    url: "https://github.com/embeddedos-org/eBoot.git"
    branch: "master"
    path: null
cache_dir: "~/.ebuild/repos"
```

## The vendored snapshots in `core/`

The repository still carries copies of both projects:

| Path | Upstream | Pinned revision | Grandfathered drift |
|---|---|---|---|
| `core/eos` | `embeddedos-org/eos` | `dc13c59` | 41 files |
| `core/eboot` | `embeddedos-org/eBoot` | `39b0925` | 46 files |

- [`core/UPSTREAM.yaml`](https://github.com/embeddedos-org/ebuild/blob/master/core/UPSTREAM.yaml) is the pin. `scripts/check_vendor_drift.py` and the `vendor-drift` workflow enforce it.
- The drift numbers may only go down. Reconciling a file means sending the change upstream or reverting it here.
- These copies are the last-resort fallback in the resolution order and print a deprecation warning. ADR-019 in the eos repository proposes replacing them with real pinned dependencies.

> [!NOTE]
> Fix EoS or eBoot bugs upstream, not in `core/`. A change made only in the vendored copy raises drift and fails the guard.

## Build everything together

```bash
ebuild integration                 # eos, eboot, eni, eai, eipc
ebuild integration --with-tests
ebuild qemu --arch aarch64         # build, then boot on QEMU
```

Both auto-detect the workspace root; pass `--workspace` to set it.

## Layers

Component trees under `layers/` are optional and **off by default**. The root `CMakeLists.txt` adds a layer only when you turn its option on and its directory exists:

| Layer | Directory | Enable with | What CMake adds |
|---|---|---|---|
| eAI | `layers/eai/` | `-DEOS_WITH_EAI=ON` | `layers/eai` |
| eNI | `layers/eni/` | `-DEOS_WITH_ENI=ON` | `layers/eni` |
| eIPC | `layers/eipc/` | `-DEOS_WITH_EIPC=ON` | the C SDK only (`layers/eipc/sdk/c`); the Go server builds with its own Makefile |
| eOSuite | `layers/eosuite/` | `-DEOS_WITH_EOSUITE=ON` | `layers/eosuite`; skipped on Windows even when on |

`-DEOS_WITH_ALL=ON` turns on all four.

## CMake directly

The root `CMakeLists.txt` resolves the repository paths itself, and accepts overrides:

```bash
cmake -B build
cmake -B build -DEOS_SOURCE_DIR=/path/to/eos
cmake -B build -DEBOOT_SOURCE_DIR=/path/to/eboot
cmake -B build -DEOS_BUILD_TESTS=ON && cmake --build build && (cd build && ctest)
```

## What ebuild generates for EoS and eBoot

| File | Consumer |
|---|---|
| `board.yaml` | EoS board definition |
| `eos_product_config.h` | EoS feature flags (`EOS_ENABLE_*`) |
| `boot.yaml` | eBoot flash layout and boot policy |
| `eboot_flash_layout.h`, `eboot_memory.ld`, `eboot_config.cmake` | eBoot build |
| `pack_image.sh` | Image packing |

See [Hardware Analysis](Hardware-Analysis) for how they are produced.

## One naming trap

The eos repository contains its own C command-line tool called `eos`, with its own `eos.yaml`. It is a different program. `ebuild` is this Python tool, driven by `build.yaml`.

Full reference: [`docs/dependency-management.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/dependency-management.md). Some examples in that document still show an older default repository URL; the defaults above are the ones in `ebuild/deps/__init__.py`.
