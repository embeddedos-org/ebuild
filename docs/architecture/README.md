# ebuild: Architecture document set

- Status: Proposed
- Last verified against: master at d30ae52
- Organisation design: EoS v10.2.1 (`.github/docs/ecosystem/`)

This directory is the architecture document set for ebuild, written to the organisation [architecture template](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture-template.md). The [adoption map](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/adoption-map.md) assigns ebuild the **full set**, and says that [architecture.md §3](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/architecture.md#3-engineering-plane-ebuild-and-eostudio) seeds [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md) and [EXECUTION-FLOW.md](EXECUTION-FLOW.md).

Every "Current state" section describes only what `master` holds at commit d30ae52 and cites repository paths. Every "Target state (v10.2.1)" section describes what the organisation design asks of ebuild and cites the ADR, contract (EC), backlog item (EB:Bnn or EInn) or open decision (OD-n) it comes from. Nothing in this set claims that ebuild is compliant, certified, production ready or released.

## Role in the ecosystem

ebuild is the **engineering control plane**: it spans the seven engineering planes EP0 to EP6 (ADR-201). It is a Python host application (`pyproject.toml`, console script `ebuild = "ebuild.cli.commands:cli"`) that reads `build.yaml` and `eos.yaml`, drives native build tools, builds firmware and Linux images, scaffolds projects and hosts the consumer side of the hardware validation contract (`HardwareGenerationGate`, EC03). It never runs on a deployed device; engineering planes are not runtime layers L1 to L10 (ADR-201).

In the [end-to-end flow](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/end-to-end-flow.md) ebuild owns or co-owns stages 1 (intent and discovery), 2 (engineering plan), 3 (protected generation, as gate consumer), 4 (native build), 5 (test orchestration) and 7 (release candidate preparation). Stage 8 names `ebuild flash` as one of three device-programming paths whose single owner is decided under EI21.

```mermaid
flowchart LR
  user["Developer or CI lane"] --> ebuild["ebuild CLI (EP0-EP6)"]
  studio["EoStudio (ebuild_backend.py)"] --> ebuild
  hw["ePhysicalAI-PCB-Hardware-Designs (V0-V4 receipts, EC03)"] --> ebuild
  stack["embeddedos-stack (stack.lock, EC08)"] -.->|"target, not consumed today"| ebuild
  ebuild --> native["Native tools: CMake, Make, Meson, Cargo, Kbuild, west, Ninja"]
  ebuild --> sim["QEMU stand-in today; EoSim target (EI22)"]
  ebuild --> rel["Release candidate (EP6)"]
  rel --> signer["Independent reviewer and signer (ADR-205)"]
```

## Audited maturity

**Beta** (Phase 1 audit, 2026-12-15, as printed in the adoption map). The adoption map prints two audit IDs for ebuild: EBUILD-001 (unsupported compliance claims, EI16) and EBUILD-002 (no green release whose tag equals the package version, EI06). ADR-208 proposes a maturity floor under which Beta needs a signed release; ebuild has none today (see [EXECUTION-FLOW.md](EXECUTION-FLOW.md)).

## Document index

| File | Content |
| --- | --- |
| [SYSTEM-OVERVIEW.md](SYSTEM-OVERVIEW.md) | Purpose, scope, context diagram, build and distribution targets |
| [COMPONENT-DESIGN.md](COMPONENT-DESIGN.md) | Python sub-packages, CLI commands, public interfaces, extension points, EP0-EP6 mapping |
| [DATA-FLOW.md](DATA-FLOW.md) | `build.yaml`, `eos.yaml`, `ebuild.lock`, recipes, receipts, caches and evidence records |
| [DEPENDENCY-GRAPH.md](DEPENDENCY-GRAPH.md) | Python and native dependencies, vendored `core/` and `layers/`, organisation repositories, licences |
| [EXECUTION-FLOW.md](EXECUTION-FLOW.md) | Entry points, build, sim, test and release sequences, workflows, end-to-end stages |
| [ERROR-HANDLING.md](ERROR-HANDLING.md) | Exit codes, timeouts, pass, fail and not-run semantics (ADR-208), logging |
| [SECURITY-ARCHITECTURE.md](SECURITY-ARCHITECTURE.md) | Assets, trust boundaries (ADR-207), signing (ADR-205), supply-chain controls |

## Organisation ADRs

The adoption map lists ADR-201, ADR-202, ADR-203, ADR-204, ADR-205 and ADR-208 for ratification (R) and ADR-209 for reference (ref). No `decisions/` directory exists in this repository at d30ae52, so no ratification record exists yet. The adoption issue [ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573) lists one `decisions/RATIFY-ADR-2nn.md` file per ADR.

| ADR | Relation | Ratification status at d30ae52 |
| --- | --- | --- |
| [ADR-201](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-201-engineering-planes-separate-from-runtime-layers.md) Engineering planes EP0-EP6 separate from runtime layers | Ratify | Not started |
| [ADR-202](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-202-product-envelope-references-native-project-files.md) Product envelope references native project files | Ratify | Not started |
| [ADR-203](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-203-one-composer-one-contract-index-domain-owned-schemas.md) One composer, one contract index, domain-owned schemas | Ratify | Not started |
| [ADR-204](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-204-two-entry-journeys-and-three-release-scopes.md) Two entry journeys and three release scopes | Ratify | Not started |
| [ADR-205](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-205-separate-draft-evidence-generation-signing-and-field-authority.md) Separate drafting, evidence, protected generation, signing, manufacturing and field execution | Ratify | Not started |
| [ADR-208](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-208-typed-evidence-per-target-operation-and-artifact.md) Typed evidence per exact target, operation and artifact | Ratify | Not started |
| [ADR-209](https://github.com/embeddedos-org/.github/blob/master/decisions/ADR-209-envirosense-first-reference-product.md) EnviroSense is the first reference product | Reference | Not started |

## Contracts produced and consumed

From the [contract index](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/contracts/contract-index.csv):

| Contract | ebuild role | Current schema reference (from the index) | Where it shows in this repository |
| --- | --- | --- | --- |
| EC01 Product intent envelope | Consumer and authority | Draft; no `project.yaml` schema exists | `ebuild/core/config.py` parses `build.yaml`; `eos.yaml` read in `ebuild/cli/commands.py` and `ebuild/cli/golden_path.py` |
| EC02 Target capability record | Consumer (registry owner with target owners) | Draft seed catalogs, no record schema | No registry files in this repository (see [DATA-FLOW.md](DATA-FLOW.md)) |
| EC03 Hardware validation and authorization | Consumer (`HardwareGenerationGate`) | Existing | `ebuild/eos_ai/hardware_gate.py`, `ebuild/eos_ai/hardware_verifier.py`, `ebuild/eos_ai/hardware_contract.py`, `ebuild/validation/receipts.py` |
| EC05 Build plan / task / result | Producer and authority | None | No plan or task record format; `ebuild/core/graph.py` and `ebuild/core/scheduler.py` are in-process only |
| EC07 Component release | Consumer (and producer of its own release) | Existing (`embeddedos-stack` component-v1) | Not consumed; `.github/workflows/release.yml` builds wheels, SBOMs and signatures |
| EC08 Stack lock / coherent release | Consumer | Existing (`embeddedos-stack` manifests) | Not consumed |
| EC13 Web/local/worker bridge | Consumer | None; EoStudio `ebuild_backend.py` calls the CLI | CLI only |
| EC17 Status/error | Consumer | None | Process exit codes only (see [ERROR-HANDLING.md](ERROR-HANDLING.md)) |

Backlog items that ebuild owns also cite EC04, EC06, EC09, EC10, EC11, EC15 and EC16; those are listed where they apply in the other files.

## Backlog items owned

Every item is a proposal (`status: proposed` in the [backlog](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/backlog/ecosystem-backlog.yaml)); none has evidence recorded yet.

| Item | Title | Role | GitHub issue |
| --- | --- | --- | --- |
| EB:B01 | Baseline and version reconciliation | Primary | [ebuild#556](https://github.com/embeddedos-org/ebuild/issues/556) |
| EB:B02a | HardwareGenerationGate core coverage | Primary | [ebuild#156](https://github.com/embeddedos-org/ebuild/issues/156) |
| EB:B02b | Hardware-scope admission and rights | Primary | [ebuild#557](https://github.com/embeddedos-org/ebuild/issues/557) |
| EB:B03 | Versioned manifest and artifact contracts | Primary | [ebuild#558](https://github.com/embeddedos-org/ebuild/issues/558) |
| EB:B04 | Read-only import and doctor | Primary | [ebuild#559](https://github.com/embeddedos-org/ebuild/issues/559) |
| EB:B05 | Native adapter SDK and real MCU fixture | Primary | [ebuild#560](https://github.com/embeddedos-org/ebuild/issues/560) |
| EB:B06 | OS and tool discovery registry | Primary | [ebuild#561](https://github.com/embeddedos-org/ebuild/issues/561) |
| EB:B07 | Dependency DAG, cache and reproducibility | Primary | [ebuild#562](https://github.com/embeddedos-org/ebuild/issues/562) |
| EB:B08 | AutoSchematic and project documents | Co-owner | [ePhysicalAI-PCB-Hardware-Designs#148](https://github.com/embeddedos-org/ePhysicalAI-PCB-Hardware-Designs/issues/148) |
| EB:B09 | Parametric enclosure and 3D print export | Co-owner | [ePhysicalAI-PCB-Hardware-Designs#149](https://github.com/embeddedos-org/ePhysicalAI-PCB-Hardware-Designs/issues/149) |
| EB:B11 | EoSim simulation and HIL evidence | Co-owner | [EoSim#190](https://github.com/embeddedos-org/EoSim/issues/190) |
| EB:B12 | Native EoS and vendor-board reference | Co-owner | [eos#616](https://github.com/embeddedos-org/eos/issues/616) |
| EB:B13 | Secure release and PR evidence | Primary | [ebuild#563](https://github.com/embeddedos-org/ebuild/issues/563) |
| EB:B14 | External developer pilot | Primary | [ebuild#564](https://github.com/embeddedos-org/ebuild/issues/564) |
| EB:B15 | Linux and vendor SDK expansion | Primary | [ebuild#565](https://github.com/embeddedos-org/ebuild/issues/565) |
| EB:B16 | Enterprise runner and robotics | Primary | [ebuild#566](https://github.com/embeddedos-org/ebuild/issues/566) |
| EB:B17 | Silicon and model compilation adapters | Primary | [ebuild#567](https://github.com/embeddedos-org/ebuild/issues/567) |
| EI03 | Hardware rights and generation-scope admission | Co-owner | [ePhysicalAI-PCB-Hardware-Designs#150](https://github.com/embeddedos-org/ePhysicalAI-PCB-Hardware-Designs/issues/150) |
| EI04 | Test evidence semantics before promotion | Co-owner | [EoSim#191](https://github.com/embeddedos-org/EoSim/issues/191) |
| EI06 | Independent build-tool release lane | Primary | [ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569) |
| EI07 | PhysicalAI-CAD draft/validation/generation boundary | Co-owner | [EoStudio#149](https://github.com/embeddedos-org/EoStudio/issues/149) |
| EI08 | Reference EnviroSense profile and coherent deployment | Co-owner | [embeddedos-stack#68](https://github.com/embeddedos-org/embeddedos-stack/issues/68) |
| EI11a | Standalone developer pilot | Primary | [ebuild#570](https://github.com/embeddedos-org/ebuild/issues/570) |
| EI16 | Claims and evidence cleanup | Co-owner | [.github#57](https://github.com/embeddedos-org/.github/issues/57) |
| EI17 | Architecture doc set wave 1 | Primary | [ebuild#571](https://github.com/embeddedos-org/ebuild/issues/571) |
| EI21 | Component boundary migrations | Co-owner | [eOffice#140](https://github.com/embeddedos-org/eOffice/issues/140) |
| EI22 | Virtual MCU chain | Primary | [ebuild#572](https://github.com/embeddedos-org/ebuild/issues/572) |

Key adoption actions from the adoption map: reconcile the Python floor and version metadata (EB:B01); pinned-by-default builds and `layers/*` pins (EB:B01); gate inventory across every protected entry point under ebuild#156 (EB:B02a); one lock file (EB:B03); one green release whose tag equals the package version (EBUILD-002), with workflows moved onto the allowlist (EI06); remove unsupported compliance claims (EBUILD-001) (EI16); correct [`docs/architecture.md`](../architecture.md), which says 18 commands while the CLI has 35 (EI17).

## Repository-local ADRs

None. The repository has neither `decisions/` nor `docs/adr/` at d30ae52. [`docs/quantize-fail-closed.md`](../quantize-fail-closed.md) records a design invariant for `ebuild quantize` but is not an ADR. The vendored-source policy that `core/UPSTREAM.yaml` enforces comes from eos ADR-019 (Proposed) and eos ADR-017, which live in the eos repository.

## Organisation design

- Package: <https://github.com/embeddedos-org/.github/tree/master/docs/ecosystem>
- End-to-end flow: <https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/end-to-end-flow.md>
- Adoption issue: [embeddedos-org/ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573)
- Backlog issues: [EB:B01 #556](https://github.com/embeddedos-org/ebuild/issues/556), [EB:B02a #156](https://github.com/embeddedos-org/ebuild/issues/156), [EB:B02b #557](https://github.com/embeddedos-org/ebuild/issues/557), [EB:B03 #558](https://github.com/embeddedos-org/ebuild/issues/558), [EB:B04 #559](https://github.com/embeddedos-org/ebuild/issues/559), [EB:B05 #560](https://github.com/embeddedos-org/ebuild/issues/560), [EB:B06 #561](https://github.com/embeddedos-org/ebuild/issues/561), [EB:B07 #562](https://github.com/embeddedos-org/ebuild/issues/562), [EB:B13 #563](https://github.com/embeddedos-org/ebuild/issues/563), [EB:B14 #564](https://github.com/embeddedos-org/ebuild/issues/564), [EB:B15 #565](https://github.com/embeddedos-org/ebuild/issues/565), [EB:B16 #566](https://github.com/embeddedos-org/ebuild/issues/566), [EB:B17 #567](https://github.com/embeddedos-org/ebuild/issues/567), [EI06 #569](https://github.com/embeddedos-org/ebuild/issues/569), [EI11a #570](https://github.com/embeddedos-org/ebuild/issues/570), [EI17 #571](https://github.com/embeddedos-org/ebuild/issues/571), [EI22 #572](https://github.com/embeddedos-org/ebuild/issues/572); co-owned items are linked in the table above.

## How to keep the set current

1. When a change touches a cited path, update the file that cites it and move the "Last verified against" line to the new commit.
2. When a backlog item lands, move its text from "Target state" to "Current state" with the evidence path (workflow job or receipt), and remove its row from the Gaps table.
3. When a `decisions/RATIFY-ADR-2nn.md` record is merged, update the ratification table above.
4. Run `npx -y markdownlint-cli2 "docs/architecture/*.md"` and check that every Mermaid block renders on GitHub.
5. Keep security findings out of this set; they follow the EI15 private-advisory track.

## Gap tracking

The gaps in this set that no existing backlog item covered are tracked in [ebuild#598](https://github.com/embeddedos-org/ebuild/issues/598) (one checklist; P1 gaps have their own linked issues). Organisation-level gaps found in the same pass became backlog items EI27 to EI35 in the [ecosystem backlog](https://github.com/embeddedos-org/.github/blob/master/docs/ecosystem/backlog/ecosystem-backlog.yaml).

## Gaps

| Gap | Evidence | Tracked by |
| --- | --- | --- |
| No ADR ratification records; no `decisions/` directory | `ls decisions docs/adr` fails at d30ae52; EI17 requires an ADR directory with ratification records | EI17 ([ebuild#571](https://github.com/embeddedos-org/ebuild/issues/571)), [ebuild#573](https://github.com/embeddedos-org/ebuild/issues/573) |
| `docs/architecture.md` says 18 commands; `ebuild --help` lists 35 | [`docs/architecture.md`](../architecture.md) line 118; `python -m ebuild --help` at d30ae52 lists 35 entries | EI17 |
| Audited maturity Beta, but ADR-208's proposed Beta floor needs a signed release, which does not exist | ADR-208 decision 4; `gh run list --workflow release.yml`: the runs for tags v3.0.0 and v3.0.1 concluded failure and no GitHub release exists for them; see [EXECUTION-FLOW.md](EXECUTION-FLOW.md) | EI06 ([ebuild#569](https://github.com/embeddedos-org/ebuild/issues/569)) |
