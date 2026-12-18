# Build File Reference

`build.yaml` is the one file ebuild needs. This page lists the keys the parser in [`ebuild/core/config.py`](https://github.com/embeddedos-org/ebuild/blob/master/ebuild/core/config.py) reads.

## Skeleton

```yaml
project:
  name: my-app            # required
  version: "1.0.0"        # default "0.0.0"

backend: auto             # auto | cmake | make | meson | cargo | ninja | kbuild

packages:
  - name: zlib
    version: "1.3.1"

targets:
  - name: mylib
    type: static_library
    sources: ["src/lib.c"]
    includes: ["include/"]

  - name: my-app
    type: executable
    sources: ["src/main.c"]
    includes: ["include/"]
    depends: ["mylib"]
    uses: ["zlib"]

toolchain:
  compiler: gcc
  arch: x86_64
```

## Top-level keys

| Key | Type | Meaning |
|---|---|---|
| `project` | mapping | `name` (required) and `version`. A flat form with `name` and `version` at the top level is also accepted |
| `backend` | string | Which backend to use. Default `auto` detects it from the project directory |
| `backend_config` | mapping | Options passed to the backend |
| `cmake` | mapping | Shorthand: its contents are merged into `backend_config`, and `backend` becomes `cmake` if it was `auto` |
| `targets` | list | Target definitions. Optional when an external build system owns the targets |
| `toolchain` | mapping | Compiler selection |
| `packages` | list | Third-party dependencies, each with `name` and optional `version` |
| `system` | mapping | System-image settings for `ebuild system`; kept separate from the backend |
| `flash` | mapping | Defaults for `ebuild flash` |

## `targets[]`

| Key | Type | Meaning |
|---|---|---|
| `name` | string | Unique within the file |
| `type` | string | `executable`, `test`, `static_library` or `shared_library` |
| `sources` | list | Source files, relative to the project directory |
| `includes` | list | Include directories |
| `cflags` | list | Compiler flags for this target |
| `ldflags` | list | Linker flags for this target |
| `defines` | list | Preprocessor definitions |
| `depends` | list | Other targets in this file; sets build order and linking |
| `uses` | list | Packages or components the target consumes, such as `zlib` or `eos` |

The list fields must be lists. A `test` target links exactly like an executable; the type exists so `ebuild test` knows what to run. On Windows the binary is `<target>.exe`.

## `toolchain`

| Key | Default | Meaning |
|---|---|---|
| `compiler` | `gcc` | Compiler driver |
| `arch` | `x86_64` | Target architecture |
| `target` | — | A predefined toolchain name: `host`, `arm-none-eabi`, `aarch64-linux-gnu`, `riscv64-linux-gnu`, `xtensa-esp32-elf` |
| `prefix` | — | Cross prefix, for example `arm-none-eabi-` |
| `sysroot` | — | Sysroot path |
| `extra_cflags` | `[]` | Flags added to every compile |
| `extra_ldflags` | `[]` | Flags added to every link |

The generated rules assume a GCC-compatible driver (`gcc`, `clang`, `arm-none-eabi-gcc`).

## Validation you can rely on

The parser stops with a clear error, before any build step, when:

- the file is not a YAML mapping, or the YAML is malformed;
- the project has no `name`;
- two targets share a name;
- a target `depends` on a target that does not exist;
- `targets`, `packages`, `toolchain`, `system`, `flash` or `backend_config` has the wrong shape;
- a package entry has no `name`;
- a target's `type` is not `executable`, `test`, `static_library` or `shared_library`;
- a target lists no `sources`;
- a target list field (`sources`, `includes`, `cflags`, …) contains something other than strings;
- `toolchain` has a key other than `compiler`, `arch`, `prefix`, `target`, `sysroot`, `extra_cflags` or `extra_ldflags`.

The toolchain itself is checked later, when it is resolved: by `ebuild build`, by `ebuild configure` for the Ninja backend, and by `ebuild test` for native test targets. They stop when `toolchain.target` is not a known toolchain, or when its compiler is not on `PATH`. `ebuild info` does not resolve the toolchain, so it reports neither.

```
[error] Toolchain error: unknown toolchain target 'arm-none-eaby'; known targets:
['aarch64-linux-gnu', 'arm-none-eabi', 'host', 'riscv64-linux-gnu', 'xtensa-esp32-elf'].
```

## Examples in the repository

| Example | Shows |
|---|---|
| [`examples/hello_world`](https://github.com/embeddedos-org/ebuild/blob/master/examples/hello_world) | One executable |
| [`examples/multi_target`](https://github.com/embeddedos-org/ebuild/blob/master/examples/multi_target) | A static library and an executable that depends on it |
| [`examples/with_packages`](https://github.com/embeddedos-org/ebuild/blob/master/examples/with_packages) | A `packages` entry and `uses` |
| [`examples/rtos_firmware`](https://github.com/embeddedos-org/ebuild/blob/master/examples/rtos_firmware) | An RTOS firmware project |
| [`examples/linux_image`](https://github.com/embeddedos-org/ebuild/blob/master/examples/linux_image) | A Linux system image project |
| [`examples/cortex_r5_safety`](https://github.com/embeddedos-org/ebuild/blob/master/examples/cortex_r5_safety) | A Cortex-R5 safety project |
| [`examples/eradar360`](https://github.com/embeddedos-org/ebuild/blob/master/examples/eradar360) | A product-style project |

## The other file: `eos.yaml`

Scaffolded projects also get an `eos.yaml`, which records the board and system kind for simulation and firmware commands:

```yaml
project:
  name: my-blink
  version: 0.1.0

toolchain:
  target: arm-none-eabi

system:
  kind: rtos
  board: stm32f4
  entry: src/main.c
  output: my-blink.bin
```

`ebuild sim` takes its default board from this file.
