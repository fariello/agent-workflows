---
subject: 99yeq-guw46
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99yeq-guw46.jsonl; use `aw show 99yeq-guw46`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99yeq-guw46

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Findings`, `## Proposed changes`, `## Scope check`, Mermaid diagrams | Omitted `agent_workflows/lane_containment.py`, five live runtime slash-command hint modules, and seven breaking test modules | Updated goal, findings (`F-01`..`F-05`), ordered change steps, scope check, `erDiagram`, and `flowchart TD` to reflect `lane_containment.py`, all 18 modified source modules, and all 21 modified test modules | Complete scope parity and diagram alignment (`PR-001`, `PR-002`, `PR-003`, `PR-006`) |
| `E-01`, `V-01` | Offered inline fallback `f"aw-{handler}"` in `build_review_prompt`, omitted `lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS`, and omitted isolated prompt-purity checks | Pinned `build_review_prompt` and `build_validate_prompt` to `engine.shim_command_name(...)`, added additive widening of `lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS`, and added `absolute_paths_outside_lane` + `tests/test_lane_prompt_purity.py` to `V-01` | Prevent isolated review/validate prompt purity failures (`PR-001`, `PR-006`) |
| `E-02`, `V-02`, `E-03`, `V-03` | Omitted `plan_readiness.py::approval_refusals`, `doctor.py::resolve_next_actions` `primary_cmd = "/aw-setup-repo"`, and five live hint producers (`status_set.py`, `check_engine.py`, `run_dispatch.py`, `attended_session.py`, `leak_sanitizer.py`); used informal `aw cli` wording | Added all five live producers and both intra-file misses, tightened `E-03` wording to `aw` CLI help/setup output, and aligned `V-02` and `V-03` verification demands | Eliminate residual bare slash-command hints and `doctor` ordering bug (`PR-003`, `PR-006`) |
| `E-04`, `V-04` | Hardcoded live manifest counts (`26`/`52`/`64`) as fixed acceptance bars and left `.aw/system/managed-sections.json` shim metadata implicit | Replaced hardcoded counts with dynamic derivation from `engine.generate_shim_members(...)` and `host_adapters.generate_adapter_bundle(...)` (noting 26/64 as current baseline only) and specified `engine._manifest_kind_and_host` recording semantics | Re-derivation convention and deterministic manifest sync (`PR-005`) |
| `E-05`, `## Deferred / out of scope`, `## Required tests / validation`, `V-05` | Omitted seven test modules that assert on changed slash commands or live committed shims (`test_lane_prompt_purity.py`, `test_question_parking.py`, `test_freeze_time_refusal.py`, `test_spec_review_attestation.py`, `test_agy_runipd_cli.py`, `test_cli_verbs.py`, `test_attended_session.py`) | Added all seven test modules across `scope_paths`, `E-05`, `## Required tests / validation`, and `V-05`, and documented the Order 02 vs Order 03 boundary in `tests/test_spec_review_attestation.py` | Keep `python3 -m pytest` merge gate green (`PR-002`) |
| `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd finalize 99yeq-guw46 ... --apply` and omitted `lane_containment.py` from cohesion rationale | Rewrote Execution contract item 5 to distinguish worker runs (`AW_EXECUTION_ROLE=worker`, runner owns finalization) from standalone runs (`aw ipd finalize`), and updated cohesion rationale | Satisfy R2 / S7 execution-contract rules (`PR-004`, `PR-006`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - switches live runner prompt dispatch (`/aw-plan-review`, `/aw-spec-review`, `/aw-verify-execution`), CLI/doctor/attention/partition/status/check remediation messages, and this repository's live `.opencode/commands/`, `.claude/commands/`, and `.agents/skills/` to `/aw-<verb>` per `DECISIONS.md` D178.
2. Private data, commits, worktree isolation, merges to main, or sandbox guards: **Yes** - touches `agent_workflows/lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS` (prompt-purity guard `R1.1`) and `agent_workflows/leak_sanitizer.py` advisory text.
3. Large or cross-cutting scope: **Yes** - five execution items across three task groups touching 18 Python modules, committed `.opencode/commands/`, `.claude/commands/`, `.agents/skills/`, `.aw/system/managed-sections.json`, and 21 test modules (`Size assessment: exception`).
4. Declared `scope_paths`: **Yes** - `.aw/records/meta/99yeq-guw46.jsonl` declared 30 paths; review added 13 missing source and test paths via `aw ipd scope add` (43 paths total).
5. Risk of data loss, breaking existing behavior, or hard-to-undo errors: **Yes** - omitting `lane_containment.py` breaks isolated runner prompt purity (`R1.1`), omitting `doctor.py` `primary_cmd` breaks `doctor.setup-needed` action ordering, and omitting any of the six undeclared breaking tests breaks the `main` merge gate.

Assigned tier: `complex`.

### Step R1

- Checked: `DECISIONS.md` D178, backlog `50gov-zib19`, Set `awnamespace` siblings (`21yuf-zam62`, `77pim-zab17`, `33neb-cev11`), `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/attention.py`, `agent_workflows/doctor.py`, `agent_workflows/cli.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/partition.py`, `agent_workflows/specs.py`, `agent_workflows/review_findings.py`, `agent_workflows/review_rereview.py`, `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/attended_session.py`, `agent_workflows/leak_sanitizer.py`, `agent_workflows/engine.py::_manifest_kind_and_host`, `agent_workflows/manifest.py`, `.aw/system/managed-sections.json`, and repo-wide test assertions across `tests/**/*.py`.
- Verified `agent_workflows/lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS` exempts only `{"/plan-review", "/spec-review"}`, so switching `build_review_prompt` and `build_validate_prompt` to `/aw-*` without widening it immediately causes `absolute_paths_outside_lane` to reject isolated review/validate prompts (`PR-001`).
- Verified six undeclared test modules (`test_question_parking.py`, `test_freeze_time_refusal.py`, `test_spec_review_attestation.py`, `test_agy_runipd_cli.py`, `test_cli_verbs.py`, `test_attended_session.py`) assert on exact slash-command strings or live committed shims changed by Order 02 (`PR-002`).
- Verified five undeclared runtime modules (`status_set.py`, `check_engine.py`, `run_dispatch.py`, `attended_session.py`, `leak_sanitizer.py`) and two intra-file omissions (`doctor.py::resolve_next_actions` `primary_cmd = "/setup-repo"` and `plan_readiness.py::approval_refusals`) still emit legacy bare slash commands (`PR-003`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, conforming; info `IPD-Z603`), `aw ipd lint --phase review-finalize --agent` after revisions, E/V 1:1 bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` parity (43 declared paths match every modified source, shim/skill/manifest, and test file 1:1), `item_dependencies: executed:77pim-zab17`, re-derivation convention (`PR-005`), and execution contract (`PR-004`).
- Fixed Execution contract item 5 to state conditional worker (`AW_EXECUTION_ROLE=worker`, runner owns finalization) vs standalone (`aw ipd finalize`) ownership (`PR-004`).
- Replaced hardcoded live manifest counts (`26`/`52`/`64`) in `E-04` and `V-04` with dynamic derivation from `engine.generate_shim_members(...)` and `host_adapters.generate_adapter_bundle(...)` (`PR-005`).

### Step R3

- Checked: `agent_workflows/lane_containment.py::absolute_paths_outside_lane` (`_ABS_PATH_RE` and `_REVIEW_SLASH_COMMAND_TOKENS`), `agent_workflows/plan_readiness.py` (`_WORKFLOW_LABEL_RE`, `_WORKFLOW_NAME_CLAUSE_RE`, `is_review_history_entry`), `agent_workflows/ipd_lint.py` (`_REVIEW_EVIDENCE_RE`), and `.aw/system/managed-sections.json` preservation of `AGENTS.md` and `.gitignore` section hashes.
- Containment safety: widening `_REVIEW_SLASH_COMMAND_TOKENS` only adds exact host slash-command tokens checked strictly at line start followed by whitespace (`(start == 0 or text[start - 1] == "\n") and (end == len(text) or text[end].isspace())`), preserving full out-of-lane absolute path detection (`R1.1`) for all filesystem paths.
- Backward compatibility: all classifier regex widenings and `_REVIEW_SLASH_COMMAND_TOKENS` remain strictly additive so historical records and legacy callers continue working with zero regressions.

### Step R4

- Checked: Engineering rubric A (atomic live shim + runner cutover, idempotence), C (single-source reuse of `engine.shim_command_name` and `engine._manifest_kind_and_host`), D (anti-regression across 21 test modules and historical classifier fixtures), E (concrete behavioral verification), and F (KISS, guiding principles P1-P16).
- Fixed all under-scope runtime and test omissions (`PR-001`, `PR-002`, `PR-003`) and tightened `E-01` to call `engine.shim_command_name(handler)` directly (`PR-006`).

### Step R5

- Checked: All eight reviewer personas from `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - QA/QC: caught `lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS` (`PR-001`) and `doctor.py::resolve_next_actions` `primary_cmd` mismatch (`PR-003`).
  - Testing/regression: caught six undeclared breaking test modules (`PR-002`), added `tests/test_lane_prompt_purity.py` coverage (`PR-001`), and eliminated hardcoded manifest count bars (`PR-005`).
  - UI/UX: caught five additional CLI/diagnostic/prompt modules (`status_set.py`, `check_engine.py`, `run_dispatch.py`, `attended_session.py`, `leak_sanitizer.py`) so users see consistent `/aw-<verb>` guidance everywhere (`PR-003`).
  - Architect: pinned `runner_shared.py` prompt builders to `engine.shim_command_name` (`PR-006`) and preserved `"plan-review"` / `"spec-review"` run-state schema stability in `review_handler_for`.
  - Software engineer: ensured `.aw/system/managed-sections.json` uses `engine._manifest_kind_and_host` semantics without side effects on `GEMINI.md` or `AGENTS.md` (`PR-005`).
  - Power user: ensured `aw oc review`, `aw agy review`, `aw oc validate`, and `aw agy validate` never face a broken window on `main`.
  - Novice: verified clear terminology, updated Mermaid diagrams, and clean CLI help strings (`PR-006`).
  - Stakeholder: verified full alignment with `DECISIONS.md` D178 and backlog `50gov-zib19`.

### Step R6

- Checked: Plan size (`5` E-items across `3` task groups, `43` declared `scope_paths`, `Size assessment: exception`) and atomic cutover cohesion.
- Split-Recommended: no
- Rationale: Runner prompt builders, `lane_containment.py`, classifiers, live CLI/diagnostic hints, this repository's committed `.opencode/commands/` and `.claude/commands/` shims, and the 21 tests that assert on them must land atomically so `main` never enters a state where live runners emit commands absent from `.opencode/commands/` or rejected by prompt containment.

### Step R7

- Checked: Set `awnamespace` orchestrator `21yuf-zam62` (Order 00) and sibling children `77pim-zab17` (Order 01, `reviewed`, `go-pending-approval`) and `33neb-cev11` (Order 03, `to-review`, `depends: executed:99yeq-guw46`).
- Verified interface alignment: `99yeq-guw46` depends on `executed:77pim-zab17` and directly consumes `engine.shim_command_name`, `engine.generate_shim_members`, and `host_adapters.generate_adapter_bundle`.
- Verified `tests/test_spec_review_attestation.py` handoff: Order 02 updates committed shim paths (`aw-spec-review.md`, `aw-spec.md`) and `specs.py` recovery assertion (`"/aw-spec-review"`), while leaving the `.aw/system/workflows/spec-review/README.md` check for Order 03 (`33neb-cev11`), which owns `.aw/system/workflows/**`.

### Step S5

- Checked: `## Open questions` in `99yeq-guw46`, `DECISIONS.md` D178, backlog `50gov-zib19`, and all findings `PR-001`..`PR-006`.
- Zero open questions remain; zero disguised human preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED`.

### Step S6

- Checked: Re-reviewed the complete revised plan after adding 13 paths to `scope_paths` (total 43) and applying all `PR-001`..`PR-006` edits.
- Verified exact 1:1 parity across `scope_paths` (18 source modules + 4 repo shim/skill/manifest paths + 21 test modules = 43), `E-01`..`E-05`, `## Required tests / validation`, and `V-01`..`V-05`, verified diagrams match the revised text, and verified `aw ipd lint --phase review-finalize --agent` passes cleanly with zero errors and zero warnings. No further pass required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | R1 / R3 / R4 (Lane containment & prompt purity) | `agent_workflows/lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS:380`, `absolute_paths_outside_lane:431-444`; `tests/test_companion_runner_integration.py:539-544` | `lane_containment.py::_REVIEW_SLASH_COMMAND_TOKENS` exempts only `"/plan-review"` and `"/spec-review"`; once `E-01` switches `build_review_prompt` and `build_validate_prompt` to `/aw-plan-review`, `/aw-spec-review`, and `/aw-verify-execution`, `_ABS_PATH_RE` flags those leading commands as out-of-lane absolute paths, breaking `R1.1` prompt purity and failing `tests/test_companion_runner_integration.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/lane_containment.py` and `tests/test_lane_prompt_purity.py` to `scope_paths`, added `E-01` item 3 to widen `_REVIEW_SLASH_COMMAND_TOKENS` additively with `"/aw-plan-review"`, `"/aw-spec-review"`, and `"/aw-verify-execution"` alongside legacy forms, and extended `V-01` and `E-05`/`V-05` with isolated prompt-purity checks. Recommendation strength: very strong. |
| PR-002 | BLOCKER | UNDER-SCOPE | R1 / R4 (Anti-regression & merge gate) | `tests/test_question_parking.py:260`; `tests/test_freeze_time_refusal.py:1204,1238`; `tests/test_spec_review_attestation.py:541-544,783`; `tests/test_agy_runipd_cli.py:1947`; `tests/test_cli_verbs.py:1065`; `tests/test_attended_session.py:122` | Six undeclared test modules pin exact slash-command strings or live committed shim paths modified by `E-01`..`E-04` and would immediately fail bare `python3 -m pytest` at merge time unless included in scope and updated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all six test modules to `scope_paths`, `E-05`, `## Required tests / validation`, and `V-05`, and explicitly scoped `tests/test_spec_review_attestation.py` to update committed shim paths and `specs.py` recovery while leaving the workflow-README assertion for Order 03 (`33neb-cev11`). Recommendation strength: very strong. |
| PR-003 | HIGH | UNDER-SCOPE | R1 / R4 (Completeness & CLI/diagnostic parity) | `agent_workflows/status_set.py:3794-3825,4094,5267,6324,6461`; `agent_workflows/check_engine.py:11611`; `agent_workflows/run_dispatch.py:513-516`; `agent_workflows/attended_session.py:81`; `agent_workflows/leak_sanitizer.py:1414`; `agent_workflows/doctor.py:1928-1929`; `agent_workflows/plan_readiness.py:1105` | Five undeclared live runtime producers emit user-facing bare slash-command hints or prompts, `E-03` item 2 updated only the `if` condition in `doctor.py::resolve_next_actions` without updating `primary_cmd = "/aw-setup-repo"`, and `E-02` item 1 omitted `plan_readiness.py::approval_refusals` (`re-run /plan-review`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all five runtime modules to `scope_paths`, `E-03`, `## Findings`, `## Proposed changes`, and `V-03`, specified `primary_cmd = "/aw-setup-repo"` in `E-03` item 2, and added `plan_readiness.py::approval_refusals` to `E-02` item 1 and `V-02`. Recommendation strength: very strong. |
| PR-004 | HIGH | IN-SCOPE | R2 / S7 (Execution contract) | `.aw/records/plans/pending/20261211-awnamespace-02-99yeq-guw46-update-runner-dispatch-classifiers-cli-hints-and-repo-shims.ipd.md:188`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:33-36` | Execution contract item 5 unconditionally instructed the executor to run `aw ipd finalize 99yeq-guw46 ... --apply`, violating plan-review rules because `AW_EXECUTION_ROLE=worker` forbids worker lifecycle finalization (`ERR_WORKER_LIFECYCLE_FORBIDDEN`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote Execution contract item 5 to assign lifecycle finalization to the runner when `AW_EXECUTION_ROLE=worker` and to the executor (`aw ipd finalize`) only in standalone sessions. Recommendation strength: very strong. |
| PR-005 | MEDIUM | IN-SCOPE | R2 / R4 (Re-derivation & manifest sync) | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; `agent_workflows/engine.py::_manifest_kind_and_host`; plan `E-04` and `V-04` | `E-04` and `V-04` hardcoded live manifest counts (`26`/`52` shims, `64` skill packages) as execution bars instead of deriving expected files from the generators, and left `.aw/system/managed-sections.json` shim metadata implicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-04` and `V-04` to derive expected shim and skill sets dynamically from `engine.generate_shim_members(...)` and `host_adapters.generate_adapter_bundle(...)` (retaining 26/64 as current context only) and specified `engine._manifest_kind_and_host` recording semantics for `.aw/system/managed-sections.json`. Recommendation strength: strong. |
| PR-006 | LOW | IN-SCOPE | R1 / P (Precision & diagram sync) | Plan `E-01` item 1, `E-03` Expected outcome, `### Component relationships and dispatch alignment`, `## Scope check` | `E-01` item 1 offered an inline fallback `f"aw-{handler}"` instead of calling `engine.shim_command_name(handler)` directly, `E-03` used informal `aw cli` wording, and diagrams did not show `lane_containment.py` or the expanded CLI/diagnostic scope. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized `E-01` items 1-2 on `engine.shim_command_name(...)`, refined `E-03` expected outcome wording, and updated both Mermaid diagrams and `## Scope check`. Recommendation strength: strong. |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
