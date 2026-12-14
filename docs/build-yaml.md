# `build.yaml` reference

`build.yaml` describes an ebuild project. `ebuild info`, `build`, `configure`
and `test` read `./build.yaml` by default; pass `--config PATH` to use another
file. The parser is `ebuild/core/config.py` (`load_config`).

Every example on this page was run against ebuild 3.0.1. The error messages
quoted below are the exact strings ebuild prints after `[error]`; parse errors
are prefixed with `Configuration error: ` (omitted in the tables for space).

## Minimal example

```yaml
project:
  name: hello_world
  version: "1.0.0"

targets:
  - name: hello
    type: executable
    sources: ["src/main.c"]
    cflags: ["-Wall", "-O2"]

toolchain:
  compiler: gcc
  arch: x86_64
```

This is `examples/hello_world/build.yaml`. `ebuild build` writes
`_build/build.ninja` and links `_build/hello` (`_build/hello.exe` on Windows).

## Top-level keys

| Key | Type | Required | Meaning |
|-----|------|----------|---------|
| `project` | mapping | yes (or flat form) | `name` (required) and `version` (default `"0.0.0"`). |
| `targets` | list | no | Things ebuild compiles itself with its Ninja backend. Omit it when an external build system (CMake, Make, ...) does the building. |
| `toolchain` | mapping | no | Compiler and cross-compilation settings. Omitted means host `gcc`. |
| `packages` | list | no | External packages, each `{name, version}`. Fetched and built by `ebuild build` (before compiling) and by `ebuild install`. |
| `backend` | string | no | `auto` (default), `ninja`, `cmake`, `make`, `meson`, `cargo` or `kbuild`. |
| `backend_config` | mapping | no | Options passed to the external backend. |
| `cmake` | mapping | no | Merged into `backend_config`; also selects `cmake` when `backend` is `auto`. |
| `system` | mapping | no | Parsed and validated as a mapping, but not read by any command in 3.0.1 (`ebuild system` takes its settings from command-line options). |
| `flash` | mapping | no | Settings for `ebuild flash`. |

### Flat form

`name` and `version` may sit at the top level instead of under `project:`:

```yaml
name: flat
version: 2          # numbers are converted to the string "2"
targets:
  - {name: a, type: executable, sources: [src/main.c]}
```

A file with neither `project.name` nor a top-level `name` fails with:

```
Configuration error: Project 'name' is required (in 'project' section or top-level).
```

## `targets`

Each entry is a mapping:

| Key | Type | Required | Meaning |
|-----|------|----------|---------|
| `name` | string | yes | Unique within the file. |
| `type` | string | yes | `executable`, `test`, `static_library` or `shared_library`. |
| `sources` | list of strings | yes, at least one | Source files, relative to the directory holding `build.yaml`. |
| `includes` | list of strings | no | Each becomes `-I<dir>`. |
| `defines` | list of strings | no | Each becomes `-D<define>`. |
| `cflags` | list of strings | no | Extra compiler flags for this target only. |
| `ldflags` | list of strings | no | Extra linker flags for this target only. |
| `depends` | list of strings | no | Names of other targets in this file that must be built first. For `executable` and `test` targets, a `static_library` listed here is also linked in; a `shared_library` dependency is ordered but not linked. |
| `uses` | list of strings | no | Names of entries in `packages`. Their include directories are added when compiling; for `executable` and `test` targets their library directories (`-L`) and libraries (`-l`) are added when linking. |

Every list field must be a YAML list of strings. Anything else is rejected,
for example `Target 'a' field 'sources' must be a list.`

`test` targets link exactly like `executable` ones. The separate type lets
`ebuild test` find and run them; see [cli-test.md](cli-test.md).

`shared_library` sources get `-fPIC` unless the target or toolchain flags
already choose a position-independence flag.

### Example: a library, a program and a test

```yaml
project:
  name: calc
  version: "0.1.0"

toolchain:
  compiler: gcc
  extra_cflags: ["-Wall"]

targets:
  - name: mathx
    type: static_library
    sources: ["src/mathx.c"]
    includes: ["include"]
    defines: ["EXTRA=0"]

  - name: calc
    type: executable
    sources: ["src/main.c"]
    includes: ["include"]
    depends: ["mathx"]

  - name: test_add
    type: test
    sources: ["tests/test_add.c"]
    includes: ["include"]
    depends: ["mathx"]
```

`ebuild info` prints the resolved build order (`mathx`, `calc`, `test_add`),
`ebuild build` produces `_build/libmathx.a` and links it into `calc` and
`test_add`, and `ebuild test` runs `test_add` and reports
`All 1 test targets passed.`

### Target errors

| Mistake | Message |
|---------|---------|
| Unknown `type` | `Target 'a' has invalid type 'binary'. Must be one of ('executable', 'test', 'static_library', 'shared_library').` |
| No `sources` | `Target 'a' must list at least one source file.` |
| `depends` names a missing target | `Target 'a' depends on unknown target 'nope'.` |
| Two targets share a name | `Found duplicate target name(s): a` |
| A list field is a scalar | `Target 'a' field 'sources' must be a list.` |

## `toolchain`

| Key | Default | Meaning |
|-----|---------|---------|
| `compiler` | `gcc` | Compiler driver (`gcc`, `clang`, `cc`, or a prefixed name such as `arm-none-eabi-gcc`), or a predefined toolchain name. |
| `arch` | `x86_64` | Target architecture. |
| `prefix` | none | Tool prefix, for example `arm-none-eabi-`. |
| `target` | none | A predefined toolchain: `host`, `arm-none-eabi`, `aarch64-linux-gnu`, `riscv64-linux-gnu` or `xtensa-esp32-elf`. Always uses the `gcc` driver (a `compiler: clang` is ignored). Sets `prefix` unless you set one, and replaces `arch` whenever it is `x86_64`, including an explicit `arch: x86_64`. |
| `sysroot` | none | Sysroot for cross-compilation. |
| `extra_cflags` | `[]` | Flags added to every target's compile. |
| `extra_ldflags` | `[]` | Flags added to every target's link. |

Unknown keys are rejected, so a typo cannot be silently ignored:

```
Configuration error: unknown 'toolchain' key(s): compilr; expected a subset of ['arch', 'compiler', 'extra_cflags', 'extra_ldflags', 'prefix', 'sysroot', 'target'].
```

`toolchain.target` is resolved when ebuild builds, not when it parses the
file. `ebuild info` therefore accepts an unknown name, or a toolchain whose
compiler is not installed, and `ebuild build` rejects both:

```
Toolchain error: unknown toolchain target 'arm-none-eaby'; known targets: ['aarch64-linux-gnu', 'arm-none-eabi', 'host', 'riscv64-linux-gnu', 'xtensa-esp32-elf'].
```

## `packages` and `uses`

```yaml
packages:
  - name: zlib
    version: "1.2.13"

targets:
  - name: compress_demo
    type: executable
    sources: ["src/main.c"]
    uses: [zlib]
```

(From `examples/with_packages/build.yaml`.) Each package needs a `name`;
`version` is optional and numbers are converted to strings. Package recipes,
search order and `ebuild install` are covered in
[dependency-management.md](dependency-management.md) and
[guides/customization.md](guides/customization.md#writing-package-recipes).

## Backend selection

The backend is chosen in this order:

1. `ebuild build --backend NAME`
2. `backend:` in `build.yaml`
3. Auto-detection (`backend: auto`, the default), which looks in the project
   directory for, in order: `CMakeLists.txt` (cmake), `meson.build` (meson),
   `Cargo.toml` (cargo), `Kconfig` or `Kbuild` (kbuild), `Makefile` or
   `makefile` (make), and otherwise uses ebuild's own Ninja generator.

When auto-detection finds an external build file but `build.yaml` declares
`targets`, ebuild builds the declared targets with its Ninja generator
instead. Set `backend:` or pass `--backend` to use the external build system
in that case.

The Ninja generator requires `targets`. With `backend: ninja` and no targets,
`ebuild build` exits 1 with a message that ends:

```
... ebuild's own ninja backend is invoked directly rather than through BackendDispatcher, and requires 'targets' in build.yaml -- add targets or choose another backend.
```
