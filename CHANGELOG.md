# Changelog

## [Unreleased]

### Added
- **Remote Package Index & Synchronization (`ebuild/packages/index_sync.py`).**
  Downloads and validates central/mirror package repository indices into a local cache
  (`~/.ebuild/index/`), caching full recipe definitions. Enforces HTTPS transport,
  path-traversal sanitization (`^[a-zA-Z0-9_-]+$`), 10s socket timeouts, and 10MB response
  size limits. Index synchronization supports air-gapped operation via `--offline` and `EBUILD_OFFLINE=1`; package archive fetching is offline-gated too (a cached archive still extracts).
- **Package Discovery & Multi-Source Search (`ebuild search`, `ebuild/packages/repository.py`).**
  Search across local project recipes, system-shipped recipes, and cached remote indices.
  Supports `--all`, `--json`, `--build-system`, and `--license` filters.
- **Index Synchronization Command (`ebuild update-index`).**
  CLI command to refresh local package and recipe index caches from remote repositories.
- **Source-Ranked Recipe Precedence (`ebuild/packages/registry.py`).**
  Enforces strict 3-tier precedence hierarchy during package resolution: project-local recipes (`./recipes/`) > system-shipped recipes (`recipes/`) > cached remote index recipes (`~/.ebuild/index/recipes/`), guaranteeing reproducible builds (§9.2) and ensuring project-level pins override remote definitions.
- **Stale Cached Recipe Pruning (`ebuild/packages/index_sync.py`, `ebuild update-index`).**
  `ebuild update-index` automatically prunes stale cached `.yaml` and `.yml` recipes from `~/.ebuild/index/recipes/` that are absent from the newly synchronized remote package index. An index that yields no usable entries is treated as a delivery fault: nothing is pruned, the cached index is left in place, and the condition is reported. Surfaced the count of pruned recipes in CLI output and returned `SyncResult`.
- **Expanded Shipped Recipes Catalog (`recipes/`).**
  Added 5 verified recipes with HTTPS release pins and SHA-256 integrity digests:
  `cjson` (v1.7.18), `nanopb` (v0.4.9.1), `lvgl` (v9.2.2), `tinyusb` (v0.18.0), and `unity` (v2.6.1).

### Performance
- **Faster start-up for every command.** `importlib.metadata` is no longer
  imported to set `ebuild.__version__`; the version is looked up on first
  use (`--version`, `package-deliverable`). Output is unchanged.
- **`build.yaml` and recipe files parse with libyaml when available.**
  Recipe scans and large configs were dominated by PyYAML's pure-Python
  parser. Only documents the two parsers are known to agree on take the fast
  path (printable ASCII, no `?`, no `|#`); everything else, and any document
  libyaml rejects, is parsed as before, so results and error messages do not
  change.
- **Ninja generation computes each target's flags and object paths once**
  instead of once per output file. `build.ninja` and
  `compile_commands.json` are byte-for-byte unchanged.
- **Duplicate-target check in `load_config` is linear** instead of quadratic.

### Fixed
- **eZip compresses the files that Add Files puts in a ZIP (EoSuite).** Add
  Files opened the archive without a compression method, so the added files
  were stored at full size while Create Zip compressed the same files. Add
  Files now uses the same method as Create Zip
  (`layers/eosuite/gui/apps/ezip.py`).
- **Minesweeper flags a cell with a right-click on macOS (EoSuite).** Tk 8.6
  on macOS reports the right button as button 2, and the game listened only to
  button 3, so a right-click did nothing. A Control-click opened the cell, mine
  or not. On macOS the game now also takes button 2 and Control-click as the
  flag click. Windows and Linux are unchanged
  (`layers/eosuite/gui/apps/minesweeper.py`).
- **`toolchain.compiler` selects the compiler again when `toolchain.target` is set.**
  Since `target:` was honoured (#171), a config that named a target ran `gcc`
  whatever `compiler:` said, so `{target: host, compiler: clang}` built with
  gcc, the #154 bug back for any config with a target. The target now supplies
  the prefix and a *recognised* `compiler:` the driver (`gcc`, `clang`, `cc`
  and their `g++`/`clang++`/`c++` spellings, with or without a prefix); an
  unrecognised value such as `clang-18` still falls back to `gcc`, as before.
  A C++ driver selects the matching C driver for `cc` and is kept for `cxx`,
  so `compiler: g++` does not compile the project's `.c` sources as C++. The
  "not found on PATH" check applies to the resolved compiler, so a target
  whose driver is not installed still fails with that existing error.
- **KiCad nets named `SCLK` are reported as an SPI clock.** In
  `KiCadParser.infer_peripheral_connections()` the I2C_SCL pattern `scl`
  was checked first and matched inside `SCLK`, so `SPI_SCLK`, `SCLK` and
  `LCD_SCLK` were listed under `I2C_SCL` and the SPI_SCK pattern's `sclk`
  could never match. The I2C pattern no longer matches `scl` followed by
  `k`; `I2C_SCLK` is still I2C (`ebuild/eos_ai/kicad_parser.py`).
- **An unquoted numeric recipe version is read as written.** YAML reads
  `version: 1.10` as the float 1.1 and `version: 01` as the int 1, so such a
  recipe registered a version it does not state, and 1.10 sorted below 1.9.
  The recipe loader now keeps a numeric `version` value's source text
  (`ebuild/packages/recipe.py`).
- **More kinds of bad recipe are skipped instead of aborting the registry
  scan, and every skip is reported.** A non-string `url:` or `package:`
  raised `AttributeError`/`TypeError` out of `PackageRegistry.scan()`, and a
  path matching `*.yaml` that cannot be read (a directory) raised `OSError`;
  either broke `ebuild build`, `ebuild add` and `ebuild list-packages`. A
  non-string `description:` or `license:` loaded and then crashed
  `ebuild search`. The text fields `package`, `url`, `build`, `description`
  and `license` must now be strings (blank means the default, so a blank
  `build:` is `cmake` rather than an error), and `scan()` skips unreadable
  paths. Recipes that fail to load used to be skipped silently; each one is
  now logged as a warning that names the file and the reason.
- **A recipe that is not YAML, not UTF-8, or has a blank `checksum:` no
  longer breaks package lookup for the whole project.**
  `PackageRegistry.scan()` skips a recipe that raises
  `RecipeError`, but a recipe file that was not valid YAML or not UTF-8
  raised `yaml.YAMLError` or `UnicodeDecodeError`, and a blank `checksum:`
  raised `AttributeError`. Any of these in `recipes/`, the shipped recipes or
  the synced index cache made `ebuild build`, `ebuild add` and
  `ebuild list-packages` fail with a traceback. They are now `RecipeError`s,
  so the bad file is skipped and the rest still resolve. A blank or null
  checksum means no checksum, and the fetcher still refuses to download a
  package without one. A `"checksum": null` in a remote index entry no
  longer aborts `ebuild update-index` either.
- **`/etc/shadow` in a built image is no longer world-readable.** It was
  written with plain `open()`, so its mode was the build host's umask
  (normally 0644) and the image shipped root's password hash readable by
  every process. Rootfs files now get an explicit target mode at the point
  they are written — 0600 for `shadow`, 0644 for public config, 0755 for
  directories and executables — so the image's permissions describe the
  target rather than whoever built it. Under a restrictive umask such as
  0077 the image previously came out with `/etc` at 0700 and unreadable
  config files (`ebuild/system/rootfs.py`, `ebuild/system/image.py`).
- **KiCad quoted strings come back as the text KiCad shows.**
  `SExprParser._parse_string` skipped over escapes while scanning but
  returned the raw slice, so a part valued `10k "thin film"` was reported
  as `10k \"thin film\"` and that text flowed into every component,
  property and net name. Escapes are now decoded as KiCad's own lexer
  decodes them (`DSNLEXER::NextTok`, non-specctra mode): `\"` `\\` `\n`
  `\r` `\t` `\a` `\b` `\f` `\v`, hex `\xHH` and octal `\NNN`, with any
  unknown pair keeping its backslash — so a `Datasheet` field reading
  `C:\parts\manual.pdf` is no longer flattened to `C:partsmanual.pdf`
  (`ebuild/eos_ai/kicad_parser.py`, `docs/ai-input-formats.md`).
- **The `make` backend on Windows runs NMAKE in the project directory.**
  It ran `nmake -C <source_dir>`, but NMAKE has no `-C`: it read it as `/C`
  (suppress output) and the directory as a target name, against the
  Makefile in the current directory. NMAKE now runs with the source
  directory as its working directory. `ebuild clean` took the same path,
  so it kept running `make -C` and left the artifacts in place on a host
  with NMAKE and no GNU make; both now share one `_make_invocation()`
  helper. The `kbuild` backend stays on GNU make on every host, since it
  drives the kernel's own Makefiles (`ebuild/build/dispatch.py`).
- **A source outside the project directory no longer breaks the Ninja
  build when two targets share it.** Object paths were `obj/<target>/` plus
  the source path verbatim, so `../common/hal.c` resolved to
  `obj/common/hal.c.o` for every target and ninja refused the manifest with
  "multiple rules generate". `..` components now map to `__` (as CMake
  does) and a leading root or drive is dropped, keeping each object in its
  own target directory. That mapping is deliberately readable rather than
  injective, so two sources in one target can still land on the same
  object; that is now a `ConfigError` naming both sources, instead of
  ninja refusing the manifest and naming only the object. A source that
  names no file at all (`""`, `"."`, `"/"`) is a `ConfigError` too, where
  it used to be an `IndexError` traceback
  (`ebuild/build/ninja_backend.py`).
- **Package URLs with a query string or fragment now fetch.** The cached
  archive was named after the URL's last segment verbatim, so
  `…/v1.0.tar.gz?raw=true` became `v1.0.tar.gz?raw=true`: extraction refused
  it as an unsupported format, and on Windows the file could not be created
  at all. The name now comes from the URL path only, falling back to the
  query for the `/download?file=x.tar.gz` form, whose path names no
  archive. Because the query no longer reaches the name, it is folded into
  the cache key instead, so two URLs differing only after the `?` no longer
  share one cached archive. A URL that does not parse, or that derives a
  name like `..`, is now a `FetchError` rather than a `ValueError` or a
  write outside the download directory (`ebuild/packages/fetcher.py`).
- **Upper-case SHA-256 checksums in recipes now verify.** Recipe validation
  accepts upper-case hex (the form PowerShell's `Get-FileHash` prints), but
  the fetcher compared it against the lower-case digest, so a correct
  archive failed with "Checksum mismatch" and was deleted on every build.
  A digest is a number, not a string, so it is now canonicalised to
  lower case as it enters `PackageRecipe`, and the two places that compare
  a digest against a previously recorded one — the `ebuild.lock` pin check
  and the build-cache `.built` marker — normalise too, so an existing
  lockfile or marker does not read as a changed pin or force a needless
  rebuild (`ebuild/packages/recipe.py`, `fetcher.py`, `resolver.py`,
  `cache.py`).
- **A rootfs boots with the hostname it was assembled with.** `rcS` ran a
  literal `hostname eos`, so an image assembled as `eos-<board>` (as the
  board build does) booted as `eos`, a name its own `/etc/hosts` does not
  resolve. `rcS` now reads `/etc/hostname`, falling back to `eos` only when
  that file is absent (`ebuild/system/rootfs.py`).
- **A rootfs assembled on Windows now boots and logs in.** Rootfs text files
  (`inittab`, `rcS`, `passwd`, `group`, `shadow`, `hostname`, `hosts`,
  `resolv.conf`) were written with `Path.write_text`, which emits CRLF on
  Windows: `rcS` began `#!/bin/sh\r` and every login shell read
  `/bin/sh\r`. They are now always written with LF line endings and UTF-8
  (`ebuild/system/rootfs.py`).
- **`ebuild build -j N` no longer reports a package that failed as
  "skipped (a dependency failed)".** The parallel scheduler remembered only
  the first failed node, so any other package that also ran and failed was
  passed to the skip callback as if it had never run. Every failed node is
  now excluded from the skip report, and each one is reported through the new
  `on_failure` callback -- only one exception can be re-raised, so without it
  the second and later failures of a parallel build reached the user nowhere
  (`ebuild/core/scheduler.py`, `ebuild/cli/commands.py`).
- **Eagle nets that span sheets are parsed as one net.**
  `EagleParser` read each sheet's `<net>` on its own, so a schematic with
  `SDA` on two sheets came back as two `SDA` nets with half the pins each,
  and `get_nets_for_part()` could not show the MCU and a sensor on another
  sheet as connected. Nets with the same name are now merged across sheets,
  as Eagle connects them.
- **Generated boot configs put SAM D flash at 0, not at STM32's 0x08000000.**
  `EosConfigGenerator.generate_boot_yaml()` wrote `flash_base: 0x08000000`
  for a SAMD51 profile, because `_flash_base_for()` had no SAM D entry and
  fell back to the STM32 address. `EosBootIntegrator` carries that base into
  `EBOOT_FLASH_BASE`, every `EBOOT_*_ADDR` and the `eboot_memory.ld` origins.
  SAM D parts now get 0x00000000, as core/eboot's `board_samd51.h` has
  (`ebuild/eos_ai/eos_config_generator.py`).
- **The hardware analyzer reads "256KB SRAM" and "2MB SPI flash".** In
  `EosHardwareAnalyzer.interpret_text()` the RAM pattern `(?:sr)?ram`
  matched "ram" or "srram" but never "sram", so every SRAM size was read as
  0, and the flash pattern needed "flash" right after the size, so "2MB SPI
  flash" gave 0 and `generate_boot_yaml` fell back to 1 MB (TASKS.md T-007).
  SRAM now matches, and words such as SPI, QSPI, NOR, internal or external
  may stand between the size and "flash" or "RAM"
  (`ebuild/eos_ai/eos_hw_analyzer.py`).
- **`ebuild system --format qcow2|squashfs` reports the tool's error even
  when it is not UTF-8.** A failed `qemu-img` or `mksquashfs` was reported
  with a strict UTF-8 decode of its stderr, so non-UTF-8 output (such as a
  rootfs file name) raised `UnicodeDecodeError` in place of `ImageError` and
  hid the tool's message. Undecodable bytes are now replaced, as the ext4
  path already does (`ebuild/system/image.py`).
- **`ebuild system --format ext4` no longer reports success when `mkfs.ext4`
  fails.** The exit status of `mkfs.ext4` was never checked, so a failed
  format still printed "Image created" and left the zero-filled file in
  `images/` as the image. The failure is now reported with `mkfs.ext4`'s own
  message, the command exits 1, and the unformatted file is removed
  (`ebuild/system/image.py`).
- **A missing or unknown cross toolchain no longer crashes `ebuild build`.**
  `build`, `configure` and `test` let `ToolchainError` escape, so a project
  whose `toolchain.target` compiler was not installed (or was misspelt) ended
  in a Python traceback. They now print `Toolchain error: <reason>` and exit 1,
  like other configuration errors.
- **Package archive downloads can no longer hang or poison the cache.**
  `PackageFetcher` downloaded with `urlretrieve()`, which has no timeout: one
  unresponsive mirror left `ebuild build` hanging until the user killed it.
  Downloads are now streamed through `urllib.request.urlopen(..., timeout=...)`
  (30 s default, configurable via `PackageFetcher(..., timeout=...)`), refuse
  anything larger than 512 MB while streaming (so a server that lies about or
  omits `Content-Length` still cannot fill the disk), and are written to a
  `.part` file renamed into place only when complete — a connection that dies
  mid-body no longer leaves a truncated archive in the download cache to
  satisfy every later fetch (`ebuild/packages/fetcher.py`).
- **Archive fetching is now gated in offline mode.** `EBUILD_OFFLINE=1` and
  `ebuild update-index --offline` already governed index synchronization;
  package archive fetching was exempt and hit the network anyway. A fetch
  whose archive is not already in the download cache now fails with a message
  naming the missing archive; a cached archive still extracts offline, so
  air-gapped rebuilds work from a warmed cache
  (`ebuild/packages/fetcher.py`).
- Shared-library Ninja link commands now preserve toolchain `extra_ldflags`
  and `sysroot`, before target linker flags and package library paths, matching
  executable targets. Previously those toolchain settings were silently ignored.
- **Dependency repositories now respect their remote default branch when no branch is configured.**
  `DepsManager.setup()` no longer falls back to `master`; with no configured branch it omits
  `--branch` so git checks out the remote's default (e.g. `main`) (`ebuild/deps/manager.py`).
- **Ninja shared-library sources compile as position-independent code.**
  Shared-library targets now default to `-fPIC`, while preserving an explicit
  PIC policy supplied by the target or toolchain
  (`ebuild/build/ninja_backend.py`).
- **`ebuild test` now finds Windows test binaries.** The Ninja edge for a
  native `type: test` target already carried the platform suffix
  (`_exe_suffix()` names it `<name>.exe` on Windows), but `ebuild test`
  rebuilt the path itself without that suffix, asked ninja to build
  `<name>`, and then looked for that unsuffixed path. Ninja reported an
  unknown target and the runner reported "built, but no binary". Both
  steps now go through the same `executable_output_path()` the edge itself
  uses (`ebuild/build/ninja_backend.py`, `ebuild/cli/commands.py`).
- **`ebuild package` now finds the Windows binary too.** It looked up
  `<build_dir>/<name>` directly instead of through `executable_output_path()`,
  so on Windows it reported "No built artifact" after a build that had
  succeeded. Now uses the same helper as `ebuild test`
  (`ebuild/cli/commands.py`).
- **`ebuild build`'s flash/RAM report went silent on Windows.**
  `_report_footprint` also looked up `<build_dir>/<name>` directly, so on
  Windows the artifact was never found and the function returned with no
  diagnostic — the report just never appeared, with no indication it was
  skipped rather than not applicable. Now uses `executable_output_path()`
  and logs at debug level when it has nothing to measure
  (`ebuild/cli/commands.py`).
- **`pytest` collection no longer aborts on Windows without gcc.**
  `tests/ebuild/test_build_dir_resolution.py` evaluated
  `subprocess.run(["gcc", "--version"])` in a `skipif`. When gcc is not
  installed, Windows raises `FileNotFoundError` instead of a non-zero
  returncode, which pytest treats as a collection ERROR and stops the
  suite. The probe now uses `shutil.which` and catches `OSError`.
- **A path containing a space produced a silently wrong `build.ninja`.** Paths
  were written into build statements unescaped, but Ninja ends the output list
  at the first unescaped `:` and splits on unescaped spaces. A build directory
  under `C:\Users\Jane Doe\` parsed into four targets instead of one, so
  `ebuild build` failed with `expected build command name` or built the wrong
  thing. `$`, spaces and `:` are now escaped in generated build statements
  (`ebuild/build/ninja_backend.py`).
- **`NinjaBackend` could not generate anything.** `_object_path()` is called by
  both `_write_ninja()` and `_write_compile_commands()`, but the method itself
  was dropped in a merge, so every `generate()` raised
  `AttributeError: 'NinjaBackend' object has no attribute '_object_path'`.
  The method and its regression tests are restored: objects are named
  `obj/<target>/<source>.o`, so a source listed by two targets compiles once
  per target instead of both targets claiming one output — which ninja rejects
  with `multiple rules generate ...` (`ebuild/build/ninja_backend.py`).
- **`ebuild.build.dispatch` was unimportable.** Two branches independently added
  an unhandled-backend `else` clause to `BackendDispatcher.configure()`; the
  merge kept both, leaving a second `else` after the first and a `SyntaxError`
  that broke every command importing the module. The duplicate is removed and
  the two clauses are consolidated into one
  (`ebuild/build/dispatch.py`).
- **`configure(backend="ninja")` no longer silently succeeds.** `ebuild build`
  routes `backend: ninja` with no `targets` into the dispatcher, which has no
  ninja configure step; the no-op let the CLI report success having built
  nothing. It now raises with a message naming the missing `targets`
  (`ebuild/build/dispatch.py`).
- **Unhandled-backend errors no longer contradict themselves.** The message
  listed `ALL_BACKENDS` as supported, which includes `ninja` — the very backend
  being rejected. Each step now reports only the backends it handles
  (`ebuild/build/dispatch.py`).
- **Ninja backend: header changes now trigger a rebuild.** The generated `cc`
  rule declared no depfile, so Ninja only knew about the sources listed in
  `build.yaml`. Editing a header left stale object files in place and the build
  reported success. The rule now compiles with `-MMD -MF $out.d` and declares
  `depfile`/`deps`, so Ninja tracks the real include graph
  (`ebuild/build/ninja_backend.py`).
- **Package registry: versions that are not purely numeric no longer raise.**
  Version ordering parsed every dot-separated component with `int()`, so a
  recipe declaring `v2.9.3` -- the upstream tag form `recipes/littlefs.yaml`
  already downloads -- made `ebuild list-packages` fail with `ValueError`.
  Prereleases (`3.6.0-rc1`), distribution revisions (`1.2.13-1`) and build
  metadata (`1.0.0+build2`) failed the same way. It also replaced the
  resolver's actionable "package not found" error, which enumerates the
  registry, with a traceback. Dot-separated integers keep their numeric
  ordering; anything else is ranked below every numeric version and ordered
  lexicographically rather than guessed at (`ebuild/packages/registry.py`).
- **Declared targets are no longer overridden by backend auto-detection.**
  Backend detection inspects only the filesystem, so a `Makefile` kept for
  `make flash`, or a `CMakeLists.txt` belonging to one subcomponent, won over
  a `build.yaml` that declared its own `targets:`. The external tool ran, none
  of the declared targets were built, no build directory was produced, and
  `ebuild build` still reported "Build completed successfully" with exit code
  0. When the backend was auto-detected and targets are declared, the ninja
  backend is now used and the choice is logged. An explicit `backend:` in
  `build.yaml` or `--backend` still takes precedence (`ebuild/cli/commands.py`).
- **A relative `--build-dir` is now anchored to the project.** ebuild created
  and reported the build directory relative to the process working directory,
  while the ninja it launched read the same relative path from
  `cfg.source_dir`. The two agree only when the working directory is the
  project directory, so `ebuild build --config sub/build.yaml` failed with
  "ninja: error: loading '_build/build.ninja': No such file or directory" one
  line after reporting that it generated that file, and `ebuild configure`
  reported success having written it where a later build would not look. A
  relative `--build-dir` now resolves against the directory containing
  `build.yaml`, as an absolute path, so both sides agree regardless of the
  working directory (`ebuild/cli/commands.py`).
- **`ebuild build` now uses `ninja_command()`.** `ebuild test` already preferred a
  `ninja` binary on PATH and fell back to `python -m ninja`. `ebuild build` still
  hardcoded the module form, so a system ninja install was not enough for the
  main command (`ebuild/cli/commands.py`).

### Added
- `ebuild.build.dispatch.UnknownBackendError`, raised for a backend a dispatch
  step does not handle. It derives from both `ValueError` and `RuntimeError`
  because the clauses it replaces raised one each and callers depend on both —
  notably the CLI's `except RuntimeError`, which turns this into a clean
  `exit 1` rather than a traceback. New code should catch
  `UnknownBackendError`.
- **Runner arguments can now override defaults via CLI, Environment, or Config.**
  The `flash` command now resolves extra tool arguments following a strict
  precedence chain. CLI passthrough (`--`) overrides the
  `EBUILD_FLASH_RUNNER_ARGS` environment variable, which in turn overrides the
  `runner_args` list in the `flash:` section of `build.yaml`. This enables
  developers to instantly customize underlying tools (like OpenOCD or ESPTool)
  without requiring new native `ebuild` flags (`ebuild/cli/commands.py`).

## [3.0.1] - 2026-05-16

### Production Release — Unified EmbeddedOS-org v3.0.1

This is the synchronized production release across all 18 EmbeddedOS-org repos.

- Refreshed governance: LICENSE, NOTICE, CITATION.cff, SECURITY.md
- CI/CD pipelines hardened: release.yml, book-build.yml, video-build.yml, deploy-pages.yml
- Release artifacts produced for: Linux x64/arm64, macOS x64/arm64, Windows x64, Docker, plus per-repo embedded/mobile/extension targets
- mdBook documentation built and deployed to GitHub Pages
- Promo video rendered and attached as a release asset

## [3.0.0] - 2026-05-13

### Production Release — Unified EmbeddedOS-org v3.0.0

This is the synchronized production release across all 18 EmbeddedOS-org repos.

- Refreshed governance: LICENSE, NOTICE, CITATION.cff, SECURITY.md
- CI/CD pipelines hardened: release.yml, book-build.yml, video-build.yml, deploy-pages.yml
- Release artifacts produced for: Linux x64/arm64, macOS x64/arm64, Windows x64, Docker, plus per-repo embedded/mobile/extension targets
- mdBook documentation built and deployed to GitHub Pages
- Promo video rendered and attached as a release asset

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-03-31

### Added
- Initial release of ebuild
- Unified monorepo build system for EoS ecosystem
- 18 CLI commands (build, clean, flash, test, analyze, sdk, release, etc.)
- Yocto-style SDK generation for 14 targets
- Deliverable packager (ZIP per target + manifest.json)
- Hardware analyzer (KiCad/YAML schematic parsing)
- Gated release pipeline (all repos must pass)
- Optional layer integration (eai, eni, eipc)
- Cross-compilation for aarch64, arm, riscv64
- Complete CI/CD pipeline with nightly, weekly, EoSim sanity, and simulation test runs
- Full cross-platform support (Linux, Windows, macOS)
- ISO/IEC standards compliance documentation
- MIT license

[0.1.0]: https://github.com/embeddedos-org/ebuild/releases/tag/v0.1.0
