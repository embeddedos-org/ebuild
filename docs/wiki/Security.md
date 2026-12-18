# Security

## Reporting a vulnerability

> [!IMPORTANT]
> **Do not open a public issue for a vulnerability.** Email **security@embeddedos.org**.

Include a description, reproduction steps and your assessment of the impact. The policy in [`SECURITY.md`](https://github.com/embeddedos-org/ebuild/blob/master/SECURITY.md) commits to a response within 48 hours, a fix within 14 days for critical issues, and CVE assignment for confirmed vulnerabilities.

`SECURITY.md` lists `0.1.x` as the supported version, while the package is at 3.0.1. If you are unsure whether a version is covered, report anyway.

## A build tool runs code

ebuild executes compilers, build systems and scripts on your machine. Keep these in mind:

| Surface | What happens | What to do |
|---|---|---|
| `build.yaml` | Its flags and sources are passed to the compiler and Ninja | Only build projects you trust |
| External backends | CMake, Make, Meson, Cargo and Kbuild projects run their own scripts | Same as running those tools directly |
| Package recipes | A recipe names a URL to download and a build system to run | Review recipes from outside the shipped set; keep the `sha256:` pin |
| Project-local `recipes/` | Takes precedence over shipped recipes of the same name | Check what a repository's `recipes/` directory overrides |
| Plugins | Any installed package can register under `ebuild.plugins` and is loaded at startup | Audit your Python environment |
| `ebuild setup`, `repos set-url` | Clones and later builds whatever repository the URL points to | Use URLs you trust; pin a branch or tag |
| `analyze --llm` | Sends the hardware description to Ollama or an OpenAI-compatible API | Leave `--llm` off for confidential designs unless the endpoint is yours |
| `flash` | Writes to a connected device | Check `--target` and `--address` |

## Safeguards in the tool

- **Checksums.** The fetcher verifies each source archive against the recipe's SHA-256 and refuses a mismatch.
- **Lockfile.** Resolved package versions are recorded for reproducibility.
- **No silent host fallback.** A cross configuration with an unknown or missing compiler fails; it does not produce a host binary.
- **Honest test results.** `ebuild test` fails when no tests ran.
- **Honest simulation results.** `ebuild sim` passes only when the guest produced output.
- **No fake artifacts.** `ebuild quantize` exits 2 and writes nothing until a backend exists.
- **Vendor drift guard.** `core/` is checked against pinned upstream revisions.
- **eCAD validation gate.** `HardwareGenerationGate` denies generation unless a pinned contract bundle verifies: full commit hashes only, no branches or tags, no dirty sources, no missing evidence, every required check passing. The CLI generators are not routed through it yet.
- **Board resolution fails closed.** An MCU with no matching eBoot board port is an error, not a guess.

## How the project guards itself

| Mechanism | Where |
|---|---|
| CodeQL | `codeql.yml` |
| OSSF Scorecard | `scorecard.yml` |
| Lint and types | `ruff`, `yamllint`, `mypy` in `ci.yml` |
| SBOM | `sbom.json` (CycloneDX), validated nightly |
| Lockfile check | Nightly |
| Vendor drift | `vendor-drift.yml` |
| License metadata | SPDX headers; DCO sign-off on commits |
| Pinned actions | Most workflow actions are pinned by commit SHA. Ten references in four workflows still use version tags: `book-build.yml` (`actions/checkout@v4`, `actions/upload-artifact@v4`, `actions/download-artifact@v4`, `softprops/action-gh-release@v2`), `eosim-sanity.yml` (`actions/checkout@v4`, `actions/setup-python@v5`), `release.yml` (`anchore/sbom-action@v0`, `sigstore/cosign-installer@v3`, `pypa/gh-action-pypi-publish@release/v1`) and `auto-assign.yml` (`actions/github-script@v7`) |

## Standards the project references

[`SECURITY-STANDARDS.md`](https://github.com/embeddedos-org/ebuild/blob/master/SECURITY-STANDARDS.md) and [`docs/compliance/`](https://github.com/embeddedos-org/ebuild/blob/master/docs/compliance) map the project to ISO/IEC 20243 (supply chain) and ISO/IEC/IEEE 15288 (lifecycle). These are references and mappings; ebuild holds no certification.
