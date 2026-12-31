# Packages and Recipes

ebuild can fetch, verify and build third-party libraries declared in `build.yaml`.

## The pipeline

```mermaid
flowchart LR
  R["Recipe<br/>YAML"] --> G["Registry"]
  G --> S["Resolver"]
  S --> F["Fetcher<br/>SHA-256 check"]
  F --> B["Builder<br/>cmake · make · meson"]
  B --> C["Cache"]
  S --> L["Lockfile"]
```

| Stage | Module | Job |
|---|---|---|
| Recipe | `packages/recipe.py` | Schema: name, version, URL, checksum, build system, dependencies |
| Registry | `packages/registry.py` | Index recipes from every source |
| Index sync | `packages/index_sync.py` | Download and validate the remote index into `~/.ebuild/index/`, with offline fallback |
| Repository | `packages/repository.py` | Search across sources |
| Resolver | `packages/resolver.py` | Dependency and version resolution |
| Fetcher | `packages/fetcher.py` | Download and verify against the pinned SHA-256 |
| Builder | `packages/builder.py` | Build with the recipe's build system |
| Cache | `packages/cache.py` | Reuse built artifacts |
| Lockfile | `packages/lockfile.py` | Record exact resolved versions |

## Shipped recipes

`ebuild list-packages` at this commit:

| Package | Version | Build | What it is |
|---|---|---|---|
| `cjson` | 1.7.18 | cmake | JSON parser in ANSI C |
| `freertos` | 11.1.0 | cmake | Real-time kernel |
| `littlefs` | 2.9.3 | make | Fail-safe filesystem for microcontrollers |
| `lvgl` | 9.2.2 | cmake | Embedded graphics library |
| `lwip` | 2.2.0 | cmake | Lightweight TCP/IP stack |
| `mbedtls` | 3.6.0 | cmake | TLS and crypto library |
| `nanopb` | 0.4.9.1 | cmake | Protocol Buffers for small targets |
| `tinyusb` | 0.18.0 | cmake | USB host and device stack |
| `unity` | 2.6.1 | cmake | Unit testing for C |
| `zlib` | 1.3.1 | cmake | Compression library |

## Using a package

```bash
ebuild search json
```

```
[info] Found 1 package(s):
   cjson v1.7.18 [cmake] (MIT) — Ultralightweight JSON parser in ANSI C
```

```bash
ebuild add cjson
```

```
[info] Found recipe: cjson v1.7.18
[ok] Added cjson v1.7.18 to build.yaml
```

That writes:

```yaml
packages:
- name: cjson
  version: 1.7.18
```

Reference it from a target and install:

```yaml
targets:
  - name: my-app
    type: executable
    sources: ["src/main.c"]
    uses: ["cjson"]
```

```bash
ebuild install      # resolve, fetch, verify, build
ebuild build
```

`ebuild add --version X` pins a version. `ebuild add --force` adds a name that has no recipe; it will not resolve until one exists.

> [!NOTE]
> The version in `build.yaml` must match a recipe. `examples/with_packages` pins zlib `1.2.13` while the shipped recipe is `1.3.1`, so `ebuild install` there stops with "Package 'zlib' v1.2.13 not found in registry". Change the pin to `1.3.1` to try it.

## Where recipes come from

Recipes are searched in this order:

1. `recipes/` in your project
2. Recipes shipped with ebuild (`ebuild/recipes/`)
3. The cached remote index (`~/.ebuild/index/`), refreshed by `ebuild update-index`

How the order applies depends on whether `build.yaml` pins a version:

- **No version pinned:** the newest version from the first source that has the package. A project recipe therefore hides newer versions shipped with ebuild.
- **Version pinned:** that exact version from whichever source has it. If two sources have the same version, the earlier one wins.

## Writing a recipe

A recipe is one YAML file. The shipped cJSON recipe:

```yaml
package: cjson
version: "1.7.18"
description: "Ultralightweight JSON parser in ANSI C"
license: MIT
url: https://github.com/DaveGamble/cJSON/archive/refs/tags/v1.7.18.tar.gz
checksum: sha256:3aa806844a03442c00769b83e99970be70fbef03735ff898f4811dd03b9f5ee5
build: cmake
configure_args:
  - -DENABLE_CJSON_TEST=OFF
  - -DBUILD_SHARED_LIBS=OFF
dependencies: []
```

| Field | Meaning |
|---|---|
| `package`, `version` | Identity |
| `description`, `license` | Shown by `search` and `list-packages` |
| `url` | Source archive |
| `checksum` | `sha256:<digest>`; the fetcher refuses a mismatch |
| `build` | Build system |
| `configure_args` | Extra arguments for the configure step |
| `dependencies` | Other packages this one needs |

Put the file in your project's `recipes/` directory and it takes precedence over a shipped recipe of the same name and version, and over any shipped version when `build.yaml` does not pin one.

## Build profiles

`packages/profiles.py` supports composable build profiles (minimal, standard, full, custom). [`docs/guides/customization.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/guides/customization.md) shows the format.

## What was and was not verified here

`search`, `list-packages` and `add` were run for this page. `ebuild install` was **not run to completion**: the environment used to write this wiki blocks downloads from third-party archive hosts, so the fetch step could not be exercised.
