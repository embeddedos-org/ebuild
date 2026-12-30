# Development

How to set up, test and submit a change. The authoritative text is [`CONTRIBUTING.md`](https://github.com/embeddedos-org/ebuild/blob/master/CONTRIBUTING.md); the [Code of Conduct](https://github.com/embeddedos-org/ebuild/blob/master/CODE_OF_CONDUCT.md) applies throughout.

## Set up

```bash
git clone https://github.com/embeddedos-org/ebuild.git
cd ebuild
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pip install ruff yamllint mypy          # the linters CI runs
```

If the editable install fails with "setup.py not found", upgrade pip first: `python3 -m pip install --upgrade pip`.

## Run what CI runs

```bash
ruff check .
yamllint .
mypy . --ignore-missing-imports --no-strict-optional --exclude '^(layers|core|promo)/'
python -m pytest tests/
```

For the C and CMake side:

```bash
cmake -B build -DEOS_BUILD_TESTS=ON && cmake --build build && (cd build && ctest)
```

## The test suite

| Directory | Test files | Covers |
|---|---|---|
| `tests/unit/` | 77 | Config, graph, backends, toolchains, packages, CLI, hardware analysis |
| `tests/ebuild/` | 16 | ebuild repository artifacts |
| `tests/functional/` | 1 | Functional flows |
| `tests/performance/` | 1 | Benchmarks (informational in CI) |
| `tests/simulation/` | 1 | Simulation |

```bash
pytest                               # everything; about 11 s
pytest tests/unit -k toolchain       # by keyword
pytest -m "not qemu"                 # skip tests that need QEMU
```

Markers defined in `pytest.ini`: `eboot`, `eos`, `ebuild`, `integration`, `cross_repo`, `qemu`, `needs_yaml`. Unknown markers are errors (`--strict-markers`). Some end-to-end tests compile C and need a compiler and Ninja; `qemu` tests skip themselves when QEMU is missing.

Standards from [`TESTING.md`](https://github.com/embeddedos-org/ebuild/blob/master/TESTING.md): break the code and watch the test fail; every fixed defect gets a regression test; tests are deterministic; never delete or skip a failing test to get green; report unrun checks as `NOT RUN`.

## Requirements for a change

1. **DCO sign-off** on every commit: `git commit -s`.
2. **SPDX header** on every new source file.
3. **A test** for new behaviour. There is no coverage threshold yet, so reviewers enforce this.
4. **Conventional Commits**: `type(scope): description`.

| Types | Scopes |
|---|---|
| `feat`, `fix`, `docs`, `test`, `build`, `refactor`, `perf`, `ci` | `eos`, `eboot`, `eai`, `eni`, `eipc`, `eosuite`, `sdk`, `ebuild` |

```
fix(ebuild): refuse an unknown toolchain target instead of using host gcc
```

A commit template is provided: `git config commit.template .gitmessage`.

## Workflow

1. Fork and branch: `git checkout -b feat/my-feature`. Keep the branch up to date.
2. Write the change, with SPDX headers and tests.
3. Run the checks above.
4. Commit with sign-off, push, open a pull request against `master`.
5. Link the issue the change addresses; a linked-issue policy check runs on pull requests.
6. A code owner approves before merge.

## Coding standards

| Language | Rules |
|---|---|
| Python | PEP 8; type hints on public functions; SPDX identifier in every file. `ruff` selects `E`, `F` and `W` |
| C (ISO C11) | `snake_case` functions and variables, `UPPER_CASE` macros, Doxygen on public APIs, no dynamic allocation in kernel or HAL code, functions return error codes with 0 for success |
| Go | `gofmt`, `golangci-lint`, SPDX identifier |
| YAML | LF line endings, checked by `yamllint` |

**Windows:** `.gitattributes` pins `*.yml` and `*.yaml` to LF. After pulling that change into an existing clone, run `git rm --cached -r . && git reset --hard HEAD` once from a clean tree, or re-clone, so the files are checked out as LF.

## Where things live

| Path | Contents |
|---|---|
| `ebuild/cli/` | Click commands (`commands.py`), `init`/`sim` (`golden_path.py`), `integration.py` |
| `ebuild/core/` | `config.py` (the `build.yaml` parser), `graph.py`, `scheduler.py` |
| `ebuild/build/` | `dispatch.py`, `ninja_backend.py`, `toolchain.py`, footprint and layout |
| `ebuild/packages/` | Recipes, registry, resolver, fetcher, builder, cache, lockfile |
| `ebuild/eos_ai/` | Hardware analyzer, parsers, generators, the eCAD gate |
| `ebuild/firmware/`, `ebuild/system/` | Firmware and flashing; rootfs, kernel, image, doctor |
| `ebuild/deps/` | The eos/eboot repository manager |
| `ebuild/plugins/` | Plugin base class and loader |
| `ebuild/templates/`, `ebuild/recipes/` | Shipped in the wheel |
| `core/` | Vendored eos and eBoot snapshots; do not edit casually |
| `layers/` | eAI, eNI, eIPC, eOSuite component trees |
| `examples/`, `hardware/`, `sdk/`, `tools/`, `scripts/` | Samples and helpers |

## Recipes for common changes

**Add a command.** Add a Click command in `ebuild/cli/commands.py` (or register one from another module in `ebuild/cli/__init__.py`), then add a unit test that invokes it through Click's test runner.

**Add a package recipe.** Add `ebuild/recipes/<name>.yaml` with a `sha256:` checksum and check that `ebuild list-packages` shows it.

**Add a template.** Add a directory under `ebuild/templates/` with `*.template` files using `{{PLACEHOLDER}}` substitution. Only `templates/*/*.template` is packaged into the wheel.

**Add a board or MCU.** Follow [`docs/guides/adding_a_board.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/guides/adding_a_board.md).

**Touch `core/`.** Prefer an upstream change. If you must change the vendored copy, read `core/UPSTREAM.yaml` first: drift may only go down.

## Continuous integration

| Workflow | When | What |
|---|---|---|
| `ci.yml` | Push and pull request | Tests on Python 3.11, 3.12 and 3.13 across Linux, macOS and Windows; `ruff`, `yamllint`, `mypy`; package build; CI gate; workflow allowlist guard |
| `ci.yml` | Push, weekly | Vendor drift: `core/` against its upstream pins |
| `ci.yml` | Push, pull request, daily | EoSim sanity and simulation checks |
| `codeql.yml` | Push, pull request, weekly | CodeQL |
| `pr-policy.yml` | Pull request | Linked-issue policy and gate; assigns the pull request to its author |
| `scheduled.yml` | 03:00 UTC daily | Nightly: full test suite, board matrix, QEMU smoke, SBOM validation, lockfile check |
| `scheduled.yml` | Mondays 06:00 UTC | Weekly superbuild |
| `scorecard.yml` | Mondays | OSSF Scorecard |
| `release.yml` | Tags | Release, and moving the `release` branch to the tag |
| `docs.yml` | Docs and media changes | Book PDF, promo video, GitHub Pages |

On a pull request the CI/CD jobs (in `ci.yml`, `codeql.yml` and `docs.yml`) run only after an approving review; before that only the workflow guard and `pr-policy.yml` run. The repository may only have the workflow files listed in `governance/workflows.json` in `embeddedos-org/.github`; add a job to one of the files above rather than a new file.

## Writing documentation

State what the code does today, verified by running it. Mark anything else as planned. Do not call a board supported because the tool can name it, and do not quote a timing nobody measured. [`docs/golden-path.md`](https://github.com/embeddedos-org/ebuild/blob/master/docs/golden-path.md) is the model to follow.

The MkDocs site is published at <https://embeddedos-org.github.io/ebuild/>.

## Reporting issues

Open a [GitHub issue](https://github.com/embeddedos-org/ebuild/issues) with your OS, Python version, the output of `ebuild doctor`, the command and the full output. Report vulnerabilities privately; see [Security](Security).
