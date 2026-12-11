---
subject: 33neb-cev11
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/33neb-cev11.jsonl; use `aw show 33neb-cev11`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 33neb-cev11

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Findings`, `## Proposed changes`, `## Scope check`, Mermaid diagrams | Omitted `tests/test_spec_review_attestation.py` and five active `.aw/records/*/README.md` files; listed `.aw/QUICKSTART.md` and `.aw/system/README.md` (which have zero slash commands); used bare filenames and hardcoded counts in diagrams | Expanded IPD acronym, added `tests/test_spec_review_attestation.py` and the five active `.aw/records/*/README.md` files, removed `.aw/QUICKSTART.md` and `.aw/system/README.md` from edit targets, used Section 11.1 `path::Symbol` and `path#Heading` citations, and aligned both Mermaid diagrams | Complete scope parity, citation conformance, and diagram alignment (`PR-001`, `PR-003`, `PR-005`, `PR-006`) |
| `E-01`, `V-01` | Claimed manifest descriptions cite `/spec`, omitted header `/list-workflows`, omitted preservation of ``interrogates and `spec-review` reviews``, and hardcoded `64` / `26` / `38` counts as fixed acceptance bars | Corrected `index.md` targets (`#Agent Workflows`, `#Workflows`, `#Running a workflow (by tool)`, body sections), explicitly preserved ``interrogates and `spec-review` reviews``, and switched to runtime re-derivation via `agent_workflows/engine.py::parse_manifest` (keeping 64/26/38 as authoring context only) | Factual accuracy, anti-regression, and re-derivation convention (`PR-001`, `PR-004`, `PR-005`) |
| `E-02`, `V-02` | Omitted the Order 03 `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` handoff from `99yeq-guw46` and omitted the `via /askme:` preservation guardrail in `.aw/system/workflows/askme/askme.md#Record project decisions` | Added `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` update (`"/spec-review"` -> `"/aw-spec-review"`), added `via /askme:` preservation guardrail, and extended `V-02` to run `tests/test_askme_command_delivery.py` and `tests/test_spec_review_attestation.py` | Prevent breaking `python3 -m pytest` merge gate (`PR-001`, `PR-003`) |
| `E-03`, `V-03` | Omitted five active `.aw/records/*/README.md` files containing bare slash commands, listed `.aw/QUICKSTART.md` and `.aw/system/README.md` (zero hits), and cited generic `## 2.0.0` instead of the exact `CHANGELOG.md` heading | Added `.aw/records/{backlog,plans/pending,prompt-library,prompts,reviews}/README.md`, removed `.aw/QUICKSTART.md` and `.aw/system/README.md` from edit targets, and cited `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` | Active documentation completeness and exact heading reference (`PR-003`, `PR-005`) |
| `E-04`, `V-04` | Hardcoded `26` shims and `64` skills and left `.aw/system/managed-sections.json` recording semantics implicit | Switched to dynamic derivation from `agent_workflows/engine.py::generate_shim_members` and `agent_workflows/host_adapters.py::generate_adapter_bundle` (including `README.md` per shim dir) and specified `agent_workflows/manifest.py` + `agent_workflows/engine.py::_manifest_kind_and_host` hash-update semantics while preserving `AGENTS.md` and `.gitignore` records | Re-derivation convention and deterministic manifest sync (`PR-004`) |
| `E-05`, `## Required tests / validation`, `V-05` | `E-05` omitted `tests/test_plan_review_step_files.py` (listed in `V-05`), sweep omitted `GUIDING_PRINCIPLES.md` and active `.aw/records/*/README.md`, and targeted suite omitted `tests/test_lane_prompt_purity.py` and `tests/test_migration_compact_shims.py` | Reconciled `E-05`, `## Required tests / validation`, and `V-05` on the same 19 targeted test modules and extended the residual sweep to cover `GUIDING_PRINCIPLES.md` and active `.aw/records/*/README.md` | Cross-section consistency and whole-Set coverage (`PR-005`) |
| `## Approval and execution gate` | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize 33neb-cev11 ... --apply` | Rewrote Execution contract item 5 to assign lifecycle finalization to the runner when `AW_EXECUTION_ROLE=worker` and to the executor (`aw ipd finalize`) only in standalone sessions (never hand-running `git mv`), and tightened items 2-3 | Satisfy R2 / S7 execution-contract rules (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - updates `.aw/system/workflows/index.md` (the workflow manifest consumed by `agent_workflows/engine.py::parse_manifest`), all workflow bodies/READMEs/lenses/templates, active user and contract documentation (`docs/cli-output-contract.md`, `docs/reporting-contract.md`, `docs/artifact-lifecycles.md`, `docs/skill-selection.md`, `README.md`, `CHANGELOG.md`), and regenerates committed `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json`.
2. Private data, commits, worktree isolation, merges to main, or sandbox guards: **No** - edits workflow markdown, user docs, generated shims/skills, `.aw/system/managed-sections.json`, and two workflow-content test modules only; touches no Python security, commit, or sandbox modules under `agent_workflows/`.
3. Large or cross-cutting scope: **Yes** - five execution items across three task groups spanning the workflow manifest, all workflow packages and templates, active docs and directory READMEs, full repo shim/skill/manifest regeneration, and whole-Set validation for Set `awnamespace` (`Size assessment: exception`).
4. Declared `scope_paths`: **Yes** - `.aw/records/meta/33neb-cev11.jsonl` declared 18 paths; review added 6 missing paths (`tests/test_spec_review_attestation.py` and five active `.aw/records/*/README.md` files) and removed 2 unmodified paths (`.aw/QUICKSTART.md` and `.aw/system/README.md`) via `aw ipd scope` (22 paths total).
5. Risk of data loss, breaking existing behavior, or hard-to-undo errors: **Yes** - omitting `tests/test_spec_review_attestation.py` or accidentally modifying `via /askme:` in `askme/askme.md` or ``interrogates and `spec-review` reviews`` in `index.md` immediately breaks `python3 -m pytest`, and stale digests in `.aw/system/managed-sections.json` or accidental edits to immutable historical records break integrity gates or historical provenance.

Assigned tier: `complex`.

### Step R1

- Checked: `DECISIONS.md` D178, backlog `50gov-zib19`, research `33tar-jot15` (`aw show 33tar-jot15 --history` and header), Set `awnamespace` siblings (`21yuf-zam62`, `77pim-zab17`, `99yeq-guw46`, and reviews for `77pim-zab17` and `99yeq-guw46`), `.aw/system/workflows/index.md`, `.aw/system/workflows/askme/askme.md`, `README.md`, `rationale.md`, `.aw/system/workflows/spec-review/README.md`, `.aw/system/workflows/research-prompt/*`, `.aw/system/workflows/templates/*`, `docs/skill-selection.md`, `docs/*.md`, `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `GUIDING_PRINCIPLES.md`, `CHANGELOG.md`, `.aw/QUICKSTART.md`, `.aw/system/README.md`, `.aw/records/**/README.md`, `.aw/system/managed-sections.json`, `agent_workflows/engine.py`, `tools/regen_agents_block.py`, and workflow-asserting test modules under `tests/test_*.py`.
- Verified `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED:259-263` pins `"/spec-review"` in `.aw/system/workflows/spec-review/README.md` (explicitly deferred to Order 03 by `99yeq-guw46`) and `ManifestAndDocumentationTests.test_index_attributes_spec_review_to_spec_review:511-517` pins ``interrogates and `spec-review` reviews`` in `.aw/system/workflows/index.md` (`PR-001`).
- Verified five active `.aw/records/*/README.md` files still contain bare `/<verb>` slash commands while `.aw/QUICKSTART.md` and `.aw/system/README.md` contain zero live slash-command references (`PR-003`).
- Verified `.aw/system/workflows/askme/askme.md:279` carries `via /askme:` pinned by `tests/test_askme_command_delivery.py:486` (`PR-003`).
- Verified `33tar-jot15` already carries `outcome=rejected`, `consumed_by=['50gov-zib19']`, and a 2026-12-08 reversal header pointing to `DECISIONS.md` D178, confirming `E-05` item 2's read-only verification premise.
- Verified exact `.aw/system/workflows/index.md` counts (9 `/aw <verb>`, 2 `aw.md`, no `/spec` in manifest descriptions, `/list-workflows` at line 6) and exact `CHANGELOG.md` heading at line 7 (`PR-005`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, conforming; info `IPD-Z603`), `aw ipd lint --phase review-finalize --agent` after revisions, E/V 1:1 bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` parity (22 declared paths match every modified workflow, doc, directory README, generated shim/skill/manifest, and test file), `item_dependencies: executed:99yeq-guw46`, re-derivation convention (`PR-004`), and execution contract (`PR-002`).
- Fixed Execution contract item 5 to distinguish worker runs (`AW_EXECUTION_ROLE=worker`, runner owns finalization) from standalone runs (`aw ipd finalize`), and tightened items 2-3 (`PR-002`).
- Replaced hardcoded live manifest counts (`64`/`26`/`38`) in `E-01`, `V-01`, `E-04`, and `V-04` with runtime re-derivation from `engine.parse_manifest`, `engine.generate_shim_members`, and `host_adapters.generate_adapter_bundle` (`PR-004`).

### Step R3

- Checked: Immutable provenance boundaries (`CHANGELOG.md` historical releases, `DECISIONS.md`, historical `.aw/records/` items, `tests/fixtures/review-pilot/`, `tools/ipdrunner/` historical runbook), `GEMINI.md` preservation, `AGENTS.md` / `.gitignore` managed-section record preservation in `.aw/system/managed-sections.json`, and `aw sanitize --agent` validation gate in `E-05`/`V-05`.
- No security or privacy defects found; plan makes no changes to access controls, credentials, or sandbox guards and runs `aw sanitize --agent` as a required whole-Set gate.

### Step R4

- Checked: Engineering rubric A (idempotent shim/skill/manifest regeneration, zero stale hashes), C (single-source reuse of `engine.parse_manifest`, `engine.generate_shim_members`, `host_adapters.generate_adapter_bundle`, `agent_workflows/manifest.py`, and `engine._manifest_kind_and_host`), D (anti-regression for `tests/test_spec_review_attestation.py`, `tests/test_askme_command_delivery.py`, `tests/test_plan_review_step_files.py`, and `tests/test_workflow_bodies_writing_standard.py`), E (concrete behavioral verification and matched 19-module targeted test list across `E-05`, `## Required tests / validation`, and `V-05`), F (KISS, no em/en dashes in user-facing prose, clear active documentation), and `## Spec / documentation sync`.
- Fixed all under-scope test and active-README omissions (`PR-001`, `PR-003`), manifest hash semantics (`PR-004`), and test-list / factual drift (`PR-005`).

### Step R5

- Checked: All eight reviewer personas from `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - QA/QC: caught the missing `tests/test_spec_review_attestation.py` handoff (`PR-001`), the `via /askme:` pin in `askme.md` (`PR-003`), and the `E-05`/`V-05` test-list mismatch (`PR-005`).
  - Testing/regression: protected `test_index_attributes_spec_review_to_spec_review` and `test_askme_command_delivery`, added `tests/test_spec_review_attestation.py` and `tests/test_askme_command_delivery.py` to `V-02`, and added `tests/test_lane_prompt_purity.py` and `tests/test_migration_compact_shims.py` to `E-05`/`V-05` (`PR-001`, `PR-003`, `PR-005`).
  - UI/UX: added the five active `.aw/records/*/README.md` directory guides so every user-facing README uses `/aw-<verb>` consistently with zero em or en dashes (`PR-003`).
  - Architect: aligned `.aw/system/managed-sections.json` updates with `agent_workflows/manifest.py` and `agent_workflows/engine.py::_manifest_kind_and_host` (`PR-004`).
  - Software engineer: removed `.aw/QUICKSTART.md` and `.aw/system/README.md` from `scope_paths` so finalize faces zero unnecessary unmodified-path acks (`PR-003`) and fixed Execution contract item 5 for worker execution (`PR-002`).
  - Power user: ensured whole-Set validation covers every `awnamespace` order (`77pim-zab17`, `99yeq-guw46`, `33neb-cev11`) including `33tar-jot15` verification and residual sweep (`PR-005`).
  - Novice: verified clear Section 11.1 citations, expanded IPD acronym, exact `CHANGELOG.md` heading, and synchronized Mermaid diagrams (`PR-006`).
  - Stakeholder: verified complete delivery of `DECISIONS.md` D178 and every Done-when criterion of backlog `50gov-zib19`.

### Step R6

- Checked: Plan size (`5` E-items across `3` task groups, `22` declared `scope_paths`, `Size assessment: exception`) and cohesion rationale.
- Split-Recommended: no
- Rationale: Updating `.aw/system/workflows/index.md`, the workflow bodies/READMEs/templates (plus the coupled `tests/test_spec_review_attestation.py` README assertion), and active repository docs in one final plan allows a single deterministic resynchronization of `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, and `.aw/system/managed-sections.json` followed by whole-Set validation on the combined tree.

### Step R7

- Checked: Set `awnamespace` orchestrator `21yuf-zam62` (Order 00) and sibling children `77pim-zab17` (Order 01, `reviewed`, `go-pending-approval`) and `99yeq-guw46` (Order 02, `reviewed`, `go-pending-approval`).
- Verified ordering dependency `item_dependencies: executed:99yeq-guw46` ensures Order 01 generators and Order 02 runner/live-shim cutover land before Order 03 updates workflow bodies/docs and runs whole-Set validation.
- Closed the cross-plan handoff from `99yeq-guw46` `E-05` / `## Deferred / out of scope` / `### Step R7` by bringing `tests/test_spec_review_attestation.py` into `33neb-cev11` (`PR-001`), and preserved `77pim-zab17` `E-03`'s `via /askme:` record-format contract in `askme/askme.md` (`PR-003`).
- Cross-plan observation (outside this single-plan review scope): orchestrator `21yuf-zam62` `E-03` and `## Completion criteria` still mention `.aw/QUICKSTART.md` and `.aw/system/README.md` (which need no edits) and do not mention `tests/test_spec_review_attestation.py` or the five additional `.aw/records/*/README.md` files; those prose summaries can be reconciled during `21yuf-zam62`'s own review.

### Step S5

- Checked: `## Open questions` in `33neb-cev11`, `DECISIONS.md` D178, backlog `50gov-zib19`, and all findings `PR-001`..`PR-006`.
- Zero open questions remain; zero disguised human preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED`.

### Step S6

- Checked: Re-reviewed the complete revised plan after updating `scope_paths` (22 declared paths) and applying all `PR-001`..`PR-006` edits.
- Verified exact 1:1 parity across `scope_paths`, `E-01`..`E-05`, `## Required tests / validation`, and `V-01`..`V-05`, verified both Mermaid diagrams match the revised text, and verified `aw ipd lint --phase review-finalize --agent` passes cleanly with zero errors and zero warnings. No further pass required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | R1 / R4 / R7 (Cross-plan test handoff & index.md pin) | `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED:259-263`; `tests/test_spec_review_attestation.py::ManifestAndDocumentationTests.test_index_attributes_spec_review_to_spec_review:511-517`; `.aw/records/plans/pending/20261211-awnamespace-02-99yeq-guw46-update-runner-dispatch-classifiers-cli-hints-and-repo-shims.ipd.md:68,129` | Order 02 (`99yeq-guw46`) explicitly deferred updating `tests/test_spec_review_attestation.py::SpecReviewPackageTests.REQUIRED` (`"/spec-review"` in `.aw/system/workflows/spec-review/README.md`) to Order 03 (`33neb-cev11`), yet `33neb-cev11` omitted `tests/test_spec_review_attestation.py` from `scope_paths`, `E-02`, and `V-02`, and did not guard ``interrogates and `spec-review` reviews`` in `.aw/system/workflows/index.md`. Editing `spec-review/README.md` without updating that assertion immediately breaks `python3 -m pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_spec_review_attestation.py` to `scope_paths` via `aw ipd scope add`, added the `SpecReviewPackageTests.REQUIRED` update (`"/spec-review"` -> `"/aw-spec-review"`) to `E-02` and `V-02`, and added the ``interrogates and `spec-review` reviews`` preservation rule to `E-01` and `V-01`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2 / S7 (Execution contract) | `.aw/records/plans/pending/20261211-awnamespace-03-33neb-cev11-update-workflow-bodies-and-docs-resync-repo-shims-and-skills.ipd.md:185`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-36` | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize 33neb-cev11 ... --apply`, violating plan-review rules because runner workers (`AW_EXECUTION_ROLE=worker`) are forbidden from calling `aw ipd finalize` (`ERR_WORKER_LIFECYCLE_FORBIDDEN`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote Execution contract item 5 to assign lifecycle finalization to the runner when `AW_EXECUTION_ROLE=worker` and to the executor (`aw ipd finalize`) only in standalone sessions (never hand-running `git mv`), and tightened items 2-3 (`--scope-reason`/`--scope-ack` and mandatory pasted runner output). Recommendation strength: very strong. |
| PR-003 | HIGH | UNDER-SCOPE | R1 / R4 (Active README completeness, scope accuracy, and `askme.md` pin) | `.aw/records/backlog/README.md:4`; `.aw/records/plans/pending/README.md:5`; `.aw/records/prompt-library/README.md:20`; `.aw/records/prompts/README.md:38,84`; `.aw/records/reviews/README.md:11,152`; `.aw/QUICKSTART.md:1-71`; `.aw/system/README.md:1-60`; `.aw/system/workflows/askme/askme.md:279`; `tests/test_askme_command_delivery.py:486` | Five active `.aw/records/*/README.md` directory guides still document bare `/<verb>` slash commands but were omitted from `scope_paths` and `E-03`; `.aw/QUICKSTART.md` and `.aw/system/README.md` contain zero live slash commands yet were declared in `scope_paths`; and `E-02` swept `.aw/system/workflows/` without warning to preserve `via /askme:` in `.aw/system/workflows/askme/askme.md#Record project decisions` (pinned by `tests/test_askme_command_delivery.py`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the five active `.aw/records/*/README.md` files to `scope_paths`, `## Goal`, `E-03`, `## Findings`, `## Proposed changes`, and `V-03`; removed `.aw/QUICKSTART.md` and `.aw/system/README.md` from `scope_paths` and edit lists; and added the `via /askme:` preservation guardrail and `tests/test_askme_command_delivery.py` check to `E-02` and `V-02`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 / R4 (Re-derivation convention & manifest sync) | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; `agent_workflows/engine.py::_manifest_kind_and_host`; `agent_workflows/engine.py::install_into_repo:9413-9416`; `.aw/system/managed-sections.json`; plan `E-01`, `V-01`, `E-04`, `V-04` | `E-01`, `V-01`, and `E-04` hardcoded live manifest counts (`64` rows, `26` verbs/shims, `38` catalog rows) as acceptance bars instead of re-deriving them from the generators (and omitted `README.md` per shim dir), and `E-04` item 3 left `.aw/system/managed-sections.json` recording semantics (`manifest.py` + `engine._manifest_kind_and_host`, section preservation, stale-key pruning) implicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-01`, `V-01`, `E-04`, and `V-04` to re-derive manifest rows, shims (including `README.md`), and skill packages dynamically from `engine.parse_manifest`, `engine.generate_shim_members`, and `host_adapters.generate_adapter_bundle`, and specified exact `agent_workflows/manifest.py` + `engine._manifest_kind_and_host` update semantics for `.aw/system/managed-sections.json`. Recommendation strength: strong. |
| PR-005 | MEDIUM | IN-SCOPE | R1 / R2 / R4 (Test-list parity, factual accuracy, and `CHANGELOG.md` heading) | `.aw/system/workflows/index.md:6,47,104-105`; `CHANGELOG.md:7`; plan `E-01`, `E-03`, `E-05`, `F-01`, `## Required tests / validation`, `V-05` | `E-05` item 3 omitted `tests/test_plan_review_step_files.py` (present in `V-05`) and the targeted Set suite omitted `tests/test_lane_prompt_purity.py` and `tests/test_migration_compact_shims.py`; `E-01`/`F-01` misreported `/spec` in manifest descriptions and `3` `aw.md` references while omitting header `/list-workflows`; `E-03` cited generic `## 2.0.0` instead of the exact heading; and `E-05` sweep omitted `GUIDING_PRINCIPLES.md` and active `.aw/records/*/README.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `E-05` item 3, `## Required tests / validation`, and `V-05` on all 19 targeted test modules; corrected `E-01` and `F-01` facts; cited `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`; and added `GUIDING_PRINCIPLES.md` and active `.aw/records/*/README.md` to the `E-05`/`V-05` sweep. Recommendation strength: strong. |
| PR-006 | LOW | IN-SCOPE | Check P / R1 (Citations, prose clarity, and diagram sync) | Plan `## Goal`, `## Findings`, `E-01`..`E-05`, `### Documentation and regeneration dependency flow` | `## Findings` cited bare filenames without Section 11.1 anchors, `E-01`..`E-05` used shortened module names instead of `agent_workflows/...::Symbol`, `## Goal` omitted the IPD expansion, and both Mermaid diagrams needed alignment with the revised scope (`tests/test_spec_review_attestation.py`, active `.aw/records/*/README.md`, and dynamic manifest resync). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized citations to Section 11.1 `path::Symbol` and `path#Heading` anchors, expanded IPD in `## Goal`, and synchronized both Mermaid diagrams and `## Scope check` with the revised plan text. Recommendation strength: strong. |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
