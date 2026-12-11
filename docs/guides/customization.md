# Customization & Plugin Development Guide

## Plugin System

ebuild defines a plugin API: classes that hook into the build lifecycle, add CLI commands, and observe package resolution. Plugins are discovered via Python [entry points](https://packaging.python.org/en/latest/specifications/entry-points/) in the `ebuild.plugins` group.

> **Status:** the plugin API (`ebuild.plugins`) is implemented, but the `ebuild` command does not call it yet. No CLI command runs plugin discovery or any hook, so an installed plugin has no effect on `ebuild build` and its commands do not appear in `ebuild --help`. Until that wiring lands, the API is usable from your own Python tooling, as shown in [Calling plugins from your own code](#calling-plugins-from-your-own-code).

### Writing a Plugin

Create a Python package with a class that extends `PluginBase`. Every hook has a no-op default, so override only the ones you need:

```python
from ebuild.plugins.base import PluginBase, BuildContext, BuildResult

class MyPlugin(PluginBase):
    """Custom build plugin example."""

    name = "my-plugin"
    version = "0.1.0"

    def on_pre_build(self, context: BuildContext) -> None:
        """Called before build dispatch."""
        print(f"Building for target: {context.target}")

    def on_post_build(self, context: BuildContext, result: BuildResult) -> None:
        """Called after build completes."""
        if result.success:
            print(f"Build succeeded in {result.duration_s:.1f}s")

    def on_package_resolve(self, package_name: str, version: str) -> None:
        """Called when a package dependency is resolved."""
        print(f"Resolved: {package_name}@{version}")

    def on_hardware_analyze(self, profile) -> None:
        """Called after hardware analysis produces a profile."""
        print(f"Detected MCU: {profile.mcu}")

    def register_commands(self, cli) -> None:
        """Register custom CLI subcommands."""
        import click

        @cli.command()
        @click.argument("name")
        def greet(name):
            """Custom greeting command."""
            click.echo(f"Hello from my-plugin, {name}!")
```

### Registering a Plugin

Add an entry point to your `pyproject.toml`:

```toml
[project.entry-points."ebuild.plugins"]
my-plugin = "my_plugin:MyPlugin"
```

Then install your plugin package:

```bash
pip install -e ./my-plugin
```

`ebuild.plugins.discover_plugins()` then finds and instantiates it. An entry point that fails to import, or that does not name a `PluginBase` subclass, is skipped with a logged warning rather than stopping discovery.

### Calling plugins from your own code

```python
from ebuild.plugins import discover_plugins, notify_pre_build, notify_post_build
from ebuild.plugins.base import BuildContext, BuildResult

discover_plugins()                      # load every installed plugin once
ctx = BuildContext(target="stm32h7")
notify_pre_build(ctx)
# ... run your build ...
notify_post_build(ctx, BuildResult(success=True, duration_s=12.5))
```

Each `notify_*` function calls the hook on every loaded plugin. An exception raised by one plugin is logged as a warning and does not stop the remaining plugins. `register_plugin_commands(cli)` does the same for `register_commands` on a Click group you own.

`discover_plugins()` caches its result after the first call that finds at least one plugin; later calls return the same objects without rescanning.

### Plugin Hooks Reference

The "intended trigger" column describes the design; see the status note above for what currently calls each hook.

| Hook | Notify function | Intended trigger | Parameters |
|------|-----------------|------------------|------------|
| `on_pre_build` | `notify_pre_build` | Before build dispatch | `BuildContext` (target, config, build_dir, ...) |
| `on_post_build` | `notify_post_build` | After the build completes | `BuildContext`, `BuildResult` (success, duration_s, artifacts, ...) |
| `on_package_resolve` | `notify_package_resolve` | When a dependency is resolved | package name, version string |
| `on_hardware_analyze` | `notify_hardware_analyze` | After hardware analysis | `HardwareProfile` |
| `register_commands` | `register_plugin_commands` | CLI startup | Click `cli` group |

## Customizing Builds

### Build Profiles

Build profiles are composable package selections. ebuild ships four: `minimal`, `standard`, `full` and `safety` (the last also sets `EOS_SAFETY_CRITICAL`, `EOS_STACK_CANARY` and `EOS_MPU_ENABLED`). A custom profile is a YAML file named `<profile>.yaml` or `<profile>.yml`:

```yaml
# profiles/sensor-node.yaml
profile: sensor-node
description: "Minimal plus crypto, without drivers"
extends: minimal          # optional: inherit a builtin or another custom profile
packages:
  - crypto
exclude:
  - drivers               # removes a package the parent includes
variables:
  EOS_LOW_POWER: "ON"
```

Rules:

- A package may not appear in both `packages` and `exclude` of the same profile.
- With `extends`, the result is the parent's packages plus this profile's `packages`, minus this profile's `exclude`. Variables merge, and the child's value wins on a clash.
- A builtin name always wins over a custom file with the same name.

Profiles are a Python API; `ebuild build` has no `--profile` option. Resolve one with:

```python
from pathlib import Path
from ebuild.packages.profiles import resolve_profile

profile = resolve_profile("sensor-node", custom_dirs=[Path("profiles")])
profile.packages    # ['core', 'crypto', 'hal']
profile.variables   # {'EOS_LOW_POWER': 'ON'}
```

### Writing Package Recipes

Package recipes are YAML files that describe external dependencies. Put project recipes in a `recipes/` directory next to `build.yaml`. ebuild searches that directory first, then the recipes shipped with ebuild (`ebuild/recipes/`), then the synced index in `~/.ebuild/index/recipes/` (relocate it with `EBUILD_INDEX_PATH`, or with `EBUILD_CACHE_DIR`, which uses `$EBUILD_CACHE_DIR/index`).

```yaml
# recipes/zlib.yaml
package: zlib
version: "1.3.1"
description: "General-purpose lossless data compression library"
license: Zlib
url: https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz
checksum: sha256:9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23
build: cmake
configure_args:
  - -DBUILD_SHARED_LIBS=OFF
  - -DSKIP_INSTALL_FILES=ON
dependencies: []
```

Recipe fields:

| Field | Required | Description |
|-------|----------|-------------|
| `package` | Yes | Package name (`name` is accepted as an alias) |
| `version` | Yes | Version string; quote it (`"1.10"`) so YAML does not read it as a number |
| `url` | Yes | Source archive URL; must be `https://` (plain `http://` is rejected) |
| `checksum` | No* | SHA-256 of the archive: 64 hex characters, optionally prefixed `sha256:`. Placeholder values are rejected |
| `build` | No | Build system: `cmake`, `autoconf`, `make`, `meson`, `custom` (default: `cmake`; `build_system` is accepted as an alias) |
| `dependencies` | No | List of package names this depends on (`depends` is accepted as an alias) |
| `configure_args` | No | Extra args for the configure step (`cmake -S/-B`, `./configure`, `meson setup`) |
| `build_args` | No | Extra args for the build step |
| `install_args` | No | Extra args for the install step |
| `patches` | No | List of patch file paths to apply |
| `description` | No | Human-readable description |
| `license` | No | SPDX license identifier |

\* A recipe without a checksum is valid, but ebuild refuses to download a package that has none, so `ebuild install`, `ebuild build` and `ebuild configure` fail for a project that declares one.

### Layer Customization

The optional layers under `layers/` are selected with CMake options, not with an `ebuild build` flag:

| CMake option | Layer |
|--------------|-------|
| `EOS_WITH_EAI` | `layers/eai` — AI layer |
| `EOS_WITH_ENI` | `layers/eni` — neural interface |
| `EOS_WITH_EIPC` | `layers/eipc/sdk/c` — secure IPC C SDK |
| `EOS_WITH_EOSUITE` | `layers/eosuite` — developer apps (not built on Windows) |
| `EOS_WITH_ALL` | All of the above |

```bash
cmake -S . -B build -DEOS_WITH_EAI=ON
```

Each option is skipped if the layer's `CMakeLists.txt` is not present. To add a new layer, create `layers/my_layer/` with its own `CMakeLists.txt`, then add a matching `option()` and `add_subdirectory(layers/my_layer)` to the root `CMakeLists.txt`.

### Template Variables

`ebuild new` creates a project from `ebuild/templates/<template>/`. It processes these template files: `main.c.template`, `build.yaml.template`, `eos.yaml.template`, `README.md.template` and `test_main.c.template`. Other files in the template directory are not copied, and a missing one is skipped with a warning. In each file it replaces these placeholders:

| Variable | Description |
|----------|-------------|
| `{{PROJECT_NAME}}` | User-provided project name |
| `{{BOARD_NAME}}` | Selected board (e.g., `tms570`) |
| `{{ARCH}}` | Architecture (e.g., `arm`) |
| `{{CORE}}` | CPU core (e.g., `cortex-r5f`) |
| `{{TOOLCHAIN}}` | Toolchain name (e.g., `arm-none-eabi`) |
| `{{VENDOR}}` | Vendor name (e.g., `ti`) |
| `{{TEMPLATE}}` | Name of the template used |

For an unknown board, `{{BOARD_NAME}}` keeps the name you typed while `{{ARCH}}`, `{{CORE}}`, `{{TOOLCHAIN}}` and `{{VENDOR}}` fall back to the `generic` (host) values. Any other `{{...}}` text is copied through unchanged.
