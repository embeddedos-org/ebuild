# Your First Project

A complete project in ten minutes: a static library, an executable that links it, and a test target. Everything here was built and run on a host with GCC.

## Layout

```
thermo/
├── build.yaml
├── include/thermo.h
├── src/thermo.c
├── src/main.c
└── tests/test_thermo.c
```

## The code

`include/thermo.h`:

```c
#ifndef THERMO_H
#define THERMO_H
int thermo_should_heat(int current_c, int target_c);
#endif
```

`src/thermo.c`:

```c
#include "thermo.h"
int thermo_should_heat(int current_c, int target_c) { return current_c < target_c; }
```

`src/main.c`:

```c
#include <stdio.h>
#include "thermo.h"
int main(void) {
    for (int t = 18; t <= 22; t++)
        printf("%d C -> heater %s\n", t, thermo_should_heat(t, 20) ? "ON" : "off");
    return 0;
}
```

`tests/test_thermo.c`:

```c
#include <assert.h>
#include <stdio.h>
#include "thermo.h"
int main(void) {
    assert(thermo_should_heat(18, 20) == 1);
    assert(thermo_should_heat(20, 20) == 0);
    assert(thermo_should_heat(22, 20) == 0);
    printf("3 checks passed\n");
    return 0;
}
```

## The build file

```yaml
project:
  name: thermo
  version: "0.1.0"

targets:
  - name: thermolib
    type: static_library
    sources: ["src/thermo.c"]
    includes: ["include/"]
    cflags: ["-Wall", "-O2"]

  - name: thermo
    type: executable
    sources: ["src/main.c"]
    includes: ["include/"]
    depends: ["thermolib"]

  - name: test_thermo
    type: test
    sources: ["tests/test_thermo.c"]
    includes: ["include/"]
    depends: ["thermolib"]

toolchain:
  compiler: gcc
  arch: x86_64
```

Three ideas carry the whole file:

- **`type`** says what a target is: `executable`, `static_library`, `shared_library` or `test`.
- **`depends`** names other targets in this file. ebuild orders the build from it and links the library in.
- **`test`** targets link like executables; `ebuild test` builds and runs them directly.

## Inspect

```bash
ebuild info
```

```
=== Targets ===
   thermolib (static_library)
   thermo (executable) depends=[thermolib]
   test_thermo (test) depends=[thermolib]

=== Build Order ===
   1. thermolib
   2. test_thermo
   3. thermo
```

```mermaid
flowchart LR
  L["thermolib<br/>static_library"] --> A["thermo<br/>executable"]
  L --> T["test_thermo<br/>test"]
```

## Build and run

```bash
ebuild build
./_build/thermo
```

```
18 C -> heater ON
19 C -> heater ON
20 C -> heater off
21 C -> heater off
22 C -> heater off
```

## Test

```bash
ebuild test
```

```
   Running test_thermo...
3 checks passed
[ok]   test_thermo: passed
[ok] All 1 test targets passed.
```

`ebuild test --filter thermo` runs only tests whose name contains the substring.

> [!NOTE]
> Here the tests are the project's own `test` targets: each one is built and run, and it passes when it exits 0. A `--filter` that matches no test target is a failure. With an external runner, a ctest, meson or cargo run that executed **no tests** is a failure even when the runner exits 0, and only the counts the runner printed are reported.

## Edit a header, rebuild

Change `thermo.h` and run `ebuild build` again. The objects that include it are rebuilt, because the generated Ninja rules use compiler depfiles (`-MMD`). `build.yaml` lists sources only; the compiler reports the headers.

## Add a library

```bash
ebuild search json
ebuild add cjson          # writes a packages: entry into build.yaml
ebuild install            # resolve, fetch, verify checksum, build
```

Then reference it from a target with `uses: [cjson]`. [Packages and Recipes](Packages-and-Recipes) explains the rest.

## Go cross

Swap the toolchain block to target a microcontroller:

```yaml
toolchain:
  target: arm-none-eabi
```

An unknown toolchain name is an error. ebuild will not quietly fall back to the host compiler and hand you a host binary. See [Backends and Toolchains](Backends-and-Toolchains).

## What you used

| Command | Did |
|---|---|
| `ebuild info` | Parsed `build.yaml`, showed targets and build order |
| `ebuild build` | Generated `_build/build.ninja` and `compile_commands.json`, ran Ninja, printed sizes |
| `ebuild test` | Built and ran the `test` target |
| `ebuild add` | Added a package entry |
