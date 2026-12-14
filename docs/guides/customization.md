# Customization & Plugin Development Guide

## Plugin System

> **Status (ebuild 3.0.1): the plugin API exists but is not wired into the CLI.**
> `ebuild/plugins/` defines `PluginBase`, `discover_plugins()` and the
> `notify_*` / `register_plugin_commands()` helpers, but no ebuild command calls
> them. An installed plugin is never loaded and its hooks never run. The rest of
> this section describes the API as defined, so plugin authors can target it.

The plugin API is designed to hook into the build lifecycle, extend CLI commands, and observe package resolution. Plugins are found via the `ebuild.plugins` Python [entry point](https://packaging.python.org/en/latest/specifications/entry-points/) group.

### Writing a Plugin

Create a Python package with a class that extends `PluginBase`:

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

`ebuild.plugins.discover_plugins()` would then find the class through that
entry point; see the status note above for why the CLI does not do so yet.

### Plugin Hooks Reference

All hooks are no-ops by default; override only the ones you need. "Intended
trigger" is the design intent, not current CLI behaviour.

| Hook | Intended trigger | Parameters |
|------|------------------|------------|
| `on_pre_build` | Before build dispatch | `BuildContext` (target, config, build_dir, source_dir, toolchain, layers, profile, extra) |
| `on_post_build` | After build completes | `BuildContext`, `BuildResult` (success, duration_s, artifacts, errors, warnings) |
| `on_package_resolve` | When a dependency is resolved | package name, version string |
| `on_hardware_analyze` | After hardware analysis | hardware profile object |
| `register_commands` | At CLI startup | Click `cli` group |

An exception raised inside a hook is caught and logged as a warning by the
`notify_*` helpers; it does not abort the caller.

## Customizing Builds

### Build Profiles

`ebuild/packages/profiles.py` implements composable build profiles that select
which packages are included. A profile file has `profile` (or `name`),
`description`, `packages`, `exclude`, `extends` (a parent profile to inherit
from) and `variables`:

```yaml
# profiles/minimal.yaml
profile: minimal
description: "Bare minimum for boot + HAL"
packages:
  - core
  - hal
  - drivers
exclude:
  - networking
  - ai
  - graphics
  - filesystem
```

```yaml
# profiles/full.yaml
profile: full
description: "Everything including AI and networking"
packages:
  - core
  - hal
  - drivers
  - networking
  - filesystem
  - ai
  - graphics
  - crypto
  - ota
  - debug
```

There is no `--profile` option on `ebuild build` in 3.0.1. Profiles are loaded
from Python (`load_profile(path)`, or `resolve_profile(name)` to follow
`extends`):

```python
from ebuild.packages.profiles import load_profile

profile = load_profile("profiles/minimal.yaml")
print(sorted(profile.effective_packages()))   # ['core', 'drivers', 'hal']
```

### Writing Package Recipes

Package recipes are YAML files that describe external dependencies. Put
project-specific recipes in the project's `recipes/` directory; they take
precedence over the recipes shipped in `ebuild/recipes/` and over cached
remote-index recipes (see [dependency-management.md](../dependency-management.md)):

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
| `version` | Yes | Version string |
| `url` | Yes | Source archive URL |
| `checksum` | No | `sha256:<hash>` for verification |
| `build` | No | Build system: `cmake`, `autoconf`, `make`, `meson`, `custom` (default: `cmake`) |
| `dependencies` | No | List of package names this depends on |
| `configure_args` | No | Extra args passed to configure/cmake |
| `build_args` | No | Extra args passed to build command |
| `install_args` | No | Extra args passed to the install step |
| `patches` | No | List of patch file paths to apply |
| `description` | No | Human-readable description |
| `license` | No | SPDX license identifier |

### Layer Customization

The optional layers in this repository (`layers/eai`, `layers/eni`,
`layers/eipc`, `layers/eosuite`) are built by the top-level `CMakeLists.txt`,
not by an ebuild command-line flag. Each is switched on with a CMake option
and added with `add_subdirectory()` only if its `CMakeLists.txt` exists
(for eipc, `layers/eipc/sdk/c/CMakeLists.txt`):

```bash
cmake -S . -B build -DEOS_WITH_EAI=ON     # or -DEOS_WITH_ALL=ON
cmake --build build
```

To add a custom layer, give it a `CMakeLists.txt` under `layers/my_layer/`,
then add a matching `option(EOS_WITH_MY_LAYER ...)` and guarded
`add_subdirectory(layers/my_layer)` to the top-level `CMakeLists.txt`,
following the existing four.

### Template Variables

Project templates live in `ebuild/templates/<template>/`. `ebuild new`
renders exactly five files from each template: `main.c.template`,
`build.yaml.template`, `eos.yaml.template`, `README.md.template` and
`test_main.c.template`; any other file in the directory is ignored. It
replaces these placeholders:

| Variable | Description |
|----------|-------------|
| `{{PROJECT_NAME}}` | User-provided project name |
| `{{BOARD_NAME}}` | Selected board (e.g., `tms570`) |
| `{{ARCH}}` | Architecture (e.g., `arm`) |
| `{{CORE}}` | CPU core (e.g., `cortex-r5f`) |
| `{{TOOLCHAIN}}` | Toolchain name (e.g., `arm-none-eabi`) |
| `{{VENDOR}}` | Vendor name (e.g., `ti`) |
| `{{TEMPLATE}}` | Template name (e.g., `rtos-app`) |

No other placeholder is substituted; any other `{{...}}` text is copied into
the project unchanged.
