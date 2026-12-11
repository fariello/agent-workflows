---
subject: 29mem-vag24
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/29mem-vag24.jsonl; use `aw show 29mem-vag24`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 29mem-vag24

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Cited "approved specification `96kuv-bif43`" without current status and used unexpanded `IPD` | Noted `96kuv-bif43` (approved 2026-10-25; currently `implementing`), expanded `Implementation Plan Document (IPD)`, and included `RULE_REGISTRY` registration | Technical writing reqs 1, 8; cross-check accuracy (`PR-001`, `PR-005`) |
| `E-01`, `E-02`, `E-04`, `V-01`, `V-04` | Omitted registering `"check.live-plan-bug-ungated"` in `check_engine.RULE_REGISTRY`, `@_with_scan_once`, `MetadataSchemaError` propagation in `check_release_gates`, and release-gate conformance test suites | Added `RULE_REGISTRY` registration (`RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07")`), `@_with_scan_once` + `_meta.scan_once()`/`ephemeral_if_uninitialized()`, `MetadataSchemaError` propagation in `check_release_gates`, and `tests/test_check_engine_release_gate.py`, `tests/test_check_release_gates_schema_error.py`, `tests/test_drift_rule_registration.py` | Prevent unregistered rule fallback and `MetadataSchemaError` regression (`PR-001`) |
| `E-01` items 2-3, `E-02` item 1, `V-02`, `## Proposed changes` | Omitted `parent_dirs=frozenset(("pending",))` scoping (leaving `reusable/` unclear), `_meta_single_token`/`_meta_declared_id6(st)`, and valid typed release-exemption checks | Mirrored `check_live_bug_gate`'s `parent_dirs`, `_meta_single_token`, `_meta_declared_id6(st)`, and `attention_contract.GATE_KINDS` / `validate_gate_ref` release-exemption handling, and updated the Mermaid diagram | Achieve full parity with `check_live_bug_gate` and avoid false positives on exempted or `reusable/` plans (`PR-002`) |
| `E-03`, `E-04`, `## Project conventions`, `## Findings`, `V-01`, `V-03`, `V-04` | Treated authoring-time pending-bug count as a fixed expectation, omitted target sections in `41tav-mey84`, omitted `spec.prose-dash` check on added lines of `41tav-mey84`, and omitted `aw specs check` | Labeled the `69nih-xed58`/`41jud-vog96` census as authoring-time context to re-derive at execution time, pinned `41tav-mey84` Sections `4.4` and `10`, checked added lines of all three edited docs/spec files for em/en dashes, and added `aw specs check` | Satisfy R2 live-artifact re-derivation convention and `spec.prose-dash` (`PR-003`, `PR-005`) |
| `E-04` item 4, `## Scope check`, `V-04`, `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd begin` and `aw ipd finalize`, omitted `Open questions:` clause and `git status --short`, and mixed `Scope-Paths` casing | Added `Open questions: none open on this plan.`, conditional managed-runner vs standalone lifecycle ownership (`C-8`), `git status --short`, and consistent `scope_paths` casing | Satisfy R2 / S7 execution-gate contract (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - registers new error-severity repository check rule `check.live-plan-bug-ungated` in `check_engine.RULE_REGISTRY`, `RELEASE_GATE_RULES`, and `check_release_gates`, and amends implemented specification `41tav-mey84`, `.aw/records/plans/README.md`, and `docs/artifact-lifecycles.md`.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - edits `check_engine.py`, tests, and documentation/spec files only.
3. Large or cross-cutting across modules or Set coordination: **No** - 4 execution items in 1 task group across 5 declared files completing Part 1 of Set `qpipe`.
4. All modified files listed in `scope_paths`: **Yes** - all 5 files (`agent_workflows/check_engine.py`, `tests/test_plan_bug_release_gate.py`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, `.aw/records/plans/README.md`, `docs/artifact-lifecycles.md`) are declared in `.aw/records/meta/29mem-vag24.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - `check_release_gates` feeds `aw check`, `aw check release-gates`, `run_preflight`, and `production_checks`; an unregistered rule, swallowed `MetadataSchemaError`, or missing release-exemption check would cause false preflight/check failures.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md`, `.aw/records/meta/29mem-vag24.jsonl`, `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md`, `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Sections `4.4` and `10`), reviewed Orders 01 and 02 (`90bof-xow27`, `39zuj-qah75`), orchestrator `80sud-kik75`, `agent_workflows/check_engine.py` (`RULE_REGISTRY:491`, `check_live_bug_gate:9827-9950`, `RELEASE_GATE_RULES:9952-9962`, `check_release_gates:9966-10020`, `check_types:6571`), `tests/test_check_engine_release_gate.py`, `tests/test_check_release_gates_schema_error.py`, `tests/test_drift_rule_registration.py`, and live pending bug plans via `_meta_records_with_fields` (`69nih-xed58`, `41jud-vog96`, both carrying `blocks_release: next`).
- Found and fixed `PR-001` (`RULE_REGISTRY`, `@_with_scan_once`, `MetadataSchemaError` propagation, and release-gate regression tests), `PR-002` (`parent_dirs=frozenset(("pending",))` and valid release-exemption parity with `check_live_bug_gate`), `PR-003` (live-artifact re-derivation, `41tav-mey84` section anchors, `spec.prose-dash` check, and `aw specs check`), `PR-004` (execution gate), and `PR-005` (spec status and Part 1 doc alignment with Orders 01 and 02).

### Step R2

- Checked: `E-01`..`E-04`, `V-01`..`V-04`, `scope_paths`, `item_dependencies: executed:39zuj-qah75`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`4/4`), qualified `96kuv-bif43` citations across `E-*` and `V-*`, live-artifact re-derivation phrasing (`PR-003`), zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` links on all three deferred items, and runtime-demonstration reachability for all four `V-*` items.
- Found and fixed `PR-004` (`## Approval and execution gate` unconditional `aw ipd begin` / `aw ipd finalize` and missing `Open questions:` clause).
- Verified `aw ipd lint --phase author --agent` (pre-edit) and `aw ipd lint --phase review-finalize --agent` (post-edit) both exited `0` (`clean`, 0 findings).

### Step R3

- Checked (full form, `complex` tier):
  - **Release-gate integrity (`96kuv-bif43 R-11`)**: `check.live-plan-bug-ungated` registers at `error` severity in `RULE_REGISTRY`, closes the `aw ipd scaffold` / `aw ipd quick` ungated-bug loophole across all pending plans, honors only valid typed release exemptions (`attention_contract.GATE_KINDS` / `validate_gate_ref`), and propagates `MetadataSchemaError` fail-closed inside `check_release_gates`.
  - **Leak and commit hygiene**: `E-04` runs `aw sanitize --agent`, checks `git status --short` and `git diff --name-only`, and commits path-scoped via `aw commit 29mem-vag24 -- <paths>`.

### Step R4

- Checked: correctness, single release-gate aggregator wiring (`aw check`, `aw check release-gates`, `run_preflight`, `production_checks`), anti-regression preservation of `MetadataSchemaError` propagation and `check_live_bug_gate` parity, behavioral testing without P16 source inspection, right-sizing (4 focused E-items, 1 task group, 5 `scope_paths`), and `## Spec / documentation sync` covering all three Part 1 docs/spec targets.
- Found and fixed `PR-001`, `PR-002`, `PR-003`, `PR-004`, and `PR-005`.

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: caught `PR-001` (missing `RULE_REGISTRY` entry and `MetadataSchemaError` handling) and `PR-002` (missing release-exemption check and `reusable/` exclusion).
  - **Testing and regression**: added `tests/test_check_engine_release_gate.py`, `tests/test_check_release_gates_schema_error.py`, `tests/test_drift_rule_registration.py`, and `aw specs check` to `E-04`/`V-04`.
  - **UI / UX**: verified `enrich_drift` supplies `observed`, `required`, and actionable `recovery` (`aw ipd set <status> <id6> --blocks-release next`) and zero em/en dashes in user docs and spec edits.
  - **Architect**: verified single-aggregator reuse (`check_release_gates` + `RELEASE_GATE_RULES`) and `check_live_bug_gate` structural parity (`D-1`).
  - **Software engineer**: pinned `41tav-mey84` Sections `4.4` and `10` so spec amendments land cleanly alongside `Attended` / `Main-Checkout` and `IPD-M113`.
  - **Power user**: verified custom `.aw/config/project.json` `release_gate_work_kinds` and typed release exemptions work identically across backlog items and pending plans.
  - **Novice**: expanded `IPD` on first use in `## Goal` and updated `## Project conventions` with exact code references (`PR-005`).
  - **Stakeholder**: verified Part 1 completes cleanly and independently of `OQ-03` and Part 2 (`21wid-qam78`, `47rut-naz27`).

### Step R6

- Checked: `E-01`..`E-04` conceptual density, 5 `scope_paths`, and Set `qpipe` partitioning. Order 03 cleanly closes Part 1 (plan-side bug release gate + Part 1 documentation sync) without coupling to `OQ-03` or Part 2.
- Split-Recommended: no

### Step R7

- Checked: Set `qpipe` orchestrator `80sud-kik75`, reviewed Orders 01 and 02 (`90bof-xow27`, `39zuj-qah75`), and Part 2 Order 05 (`21wid-qam78`).
- Verified `item_dependencies: executed:39zuj-qah75`, consistent Part 1 documentation of `IPD-M114` (`IPD-Q501` preserved), `aw ipd quick` / `aw ipd scaffold --quick` auto-Order and `--blocks-release` behavior, and clean partition of `docs/artifact-lifecycles.md` Part 1 (here) vs Part 2 (`21wid-qam78`).

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (every deferred item carries a valid `- Carrier:`), and all five findings (`PR-001`..`PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded one reversible decision (`D-1`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T151251Z-3367265/05-29mem-vag24/attempt-1/outcomes/05-29mem-vag24.json`.

### Step S6

- No `E-*`/`V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, and no new ambiguities were introduced; re-read all revised sections and confirmed `aw ipd lint --phase review-finalize --agent` exits `0` (`clean`, 0 findings).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R1 (References) & R4 (Correctness / Registration) | `.aw/records/plans/pending/20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md:20-27`; `agent_workflows/check_engine.py:491-493,9989-10020`; `tests/test_drift_rule_registration.py:36-45`; `tests/test_check_release_gates_schema_error.py` | `E-01` omitted registering `"check.live-plan-bug-ungated"` in `check_engine.RULE_REGISTRY`, decorating `check_live_plan_bug_gate` with `@_with_scan_once` + `_meta.scan_once()`/`ephemeral_if_uninitialized()`, and propagating `MetadataSchemaError` in `check_release_gates`, and `E-04` omitted the release-gate and rule-registration regression suites. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `RULE_REGISTRY` registration (`RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07")`), `@_with_scan_once`, `MetadataSchemaError` propagation in `check_release_gates`, and `tests/test_check_engine_release_gate.py`, `tests/test_check_release_gates_schema_error.py`, and `tests/test_drift_rule_registration.py` across `E-01`, `E-02`, `E-04`, `V-01`, and `V-04`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 (Correctness / Parity) | `.aw/records/plans/pending/20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md:22-23`; `agent_workflows/check_engine.py::check_live_bug_gate:9893-9926` | `E-01` did not specify `parent_dirs=frozenset(("pending",))` (leaving `reusable/` unclear), `_meta_single_token`/`_meta_declared_id6(st)`, or checking valid typed release exemptions (`attention_contract.GATE_KINDS` / `validate_gate_ref`) mirroring `check_live_bug_gate`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `V-02`, and `## Proposed changes` to mirror `check_live_bug_gate`'s `parent_dirs`, token helpers, and valid release-exemption check (`D-1`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 (Live-artifact re-derivation) & R4 (Doc/spec checks) | `.aw/records/plans/pending/20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md:36-43,51,57,65,118,128`; `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md:148,500` | Treated the authoring-time pending bug count as a fixed expectation, omitted target section anchors (`4.4` and `10`) in `41tav-mey84`, omitted em/en dash verification on added lines of `41tav-mey84` (`spec.prose-dash`), and omitted `aw specs check` in `E-04`/`V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Marked the pending-bug census as authoring-time context to re-derive at execution time, pinned `41tav-mey84` Sections `4.4` and `10`, checked added diff lines of all three edited files for em/en dashes, and added `aw specs check` to `E-04`/`V-04`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 (Executability / G) & S7 (Execution gate) | `.aw/records/plans/pending/20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md:49,133,142`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd begin` and `aw ipd finalize` (ignoring managed runner lane ownership where `C-8` forbids worker-role `begin`/`finalize`) and omitted `Open questions:`; `E-04` omitted `git status --short` and mixed `Scope-Paths` casing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `Open questions: none open on this plan.` and conditional managed-runner vs standalone lifecycle ownership (`C-8`) in `## Approval and execution gate`, added `git status --short` in `E-04`/`V-04`, and standardized `scope_paths` casing. Recommendation strength: very strong. |
| PR-005 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 1, 8) & R7 (Cross-plan) | `.aw/records/plans/pending/20261211-qpipe-03-29mem-vag24-add-plan-side-bug-release-gate-check-and-part-1-quick-pipeli.ipd.md:12,37-39`; reviewed `90bof-xow27:37-49`; reviewed `39zuj-qah75:21-33` | `## Goal` omitted `96kuv-bif43`'s current `implementing` status and left `IPD` unexpanded; `E-03` items 1-2 needed alignment with reviewed Orders 01 and 02 (`IPD-Q501` preservation alongside `IPD-M114`, `]` glob character, `--blocks-release` defaulting/`-` opt-out, auto-Order). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` with `implementing` status and expanded `Implementation Plan Document (IPD)`, and aligned `E-03` items 1-2 with reviewed Orders 01 and 02. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `check_live_plan_bug_gate` honor valid typed release exemptions (`release_exempt_kind` + `release_exempt_ref`) and restrict scans strictly to `parent_dirs=frozenset(("pending",))`? | Yes: mirror `check_live_bug_gate`'s valid typed release-exemption check (`attention_contract.GATE_KINDS` and `validate_gate_ref`) and scan strictly `parent_dirs=frozenset(("pending",))` so `executed/`, `superseded/`, `not-executed/`, and `reusable/` plans are never flagged. | Flag all pending bug plans ignoring release exemptions or scan all plan directories (rejected: diverges from `check_live_bug_gate` and risks false positives on validly exempted or `reusable/` plans). | `agent_workflows/check_engine.py::check_live_bug_gate:9893-9918`; `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md:446-453`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
