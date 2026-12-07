---
id: 27sum-pek43
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/27sum-pek43.jsonl; use `aw show 27sum-pek43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix audit diff_basis, restore 88xer-zeq68 AC-8 tests, advance spec

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the remaining code, test, and specification-transition gaps handed off by graduated backlog item `57xug-bur81` (`.aw/records/backlog/graduated/20261025-specaudit-01-57xug-bur81-88xer-zeq68-restore-tests.backlog.md`) for draft specification `88xer-zeq68` (`.aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md`) on `main`. Executed Implementation Plan Document (IPD) `52hoh-kes43` already restored Acceptance Criteria (AC) 3, 4, 6, and 7 behavioral tests in `tests/test_agy_runipd_audit.py` and updated `Implemented-by` on specification `88xer-zeq68`. This plan removes the undefined `lifecycle-commit` value from the audit prompt schema and docstring in `agent_workflows/runner_shared.py`, adds behavioral AC-3 schema and AC-8 single-composer delegation tests in `tests/test_agy_runipd_audit.py`, and advances specification `88xer-zeq68` from `draft` to `to-review` without forging human approval.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Remove undefined `lifecycle-commit` `diff_basis` reference

- [x] E-01 Remove the undefined `lifecycle-commit` `diff_basis` value from `agent_workflows/runner_shared.py::_build_audit_prompt` and the matching stale phrase from `agent_workflows/runner_shared.py::build_verifier_prompt`.
  1. In `agent_workflows/runner_shared.py::_build_audit_prompt`, change the Audit Outcome JSON schema line from `"diff_basis": "receipt|lifecycle-commit|operator|none",` to `"diff_basis": "receipt|operator|none",` so the prompt advertises only the three values defined in specification `88xer-zeq68` Requirement 4 (`R-4`) and Acceptance Criterion 3 (`AC-3`) and produced by `agent_workflows/runner_shared.py::plan_audit_target` (`AUDIT_BASIS_RECEIPT`, `AUDIT_BASIS_OPERATOR`, and `AUDIT_BASIS_NONE`).
  2. In the docstring of `agent_workflows/runner_shared.py::build_verifier_prompt`, remove `"the plan's lifecycle commit, "` from the `diff_basis` parameter description so it reads `(a surviving begin receipt's base, an operator-supplied revision, or nothing)`.
  3. Do not modify the in-run verifier prompt branch (`audit=False`) in `agent_workflows/runner_shared.py::build_verifier_prompt`; its output must remain byte-identical (specification `88xer-zeq68` Requirement 13 and AC-7).
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::_build_audit_prompt` advertises `"diff_basis": "receipt|operator|none"`, neither `build_verifier_prompt` nor `_build_audit_prompt` mentions `lifecycle-commit` or `the plan's lifecycle commit`, and the in-run verifier prompt (`audit=False`) is unchanged.
  - Execution state: performed

### Task group 2: Restore behavioral AC-3 schema and AC-8 single-composer delegation tests

- [x] E-02 Add behavioral tests in `tests/test_agy_runipd_audit.py` verifying the audit prompt `diff_basis` schema bijection (AC-3) and single-composer host delegation plus shared-clause reuse (AC-8).
  1. **Audit prompt `diff_basis` schema bijection (AC-3)**: add assertions (in a dedicated test method or new test class in `tests/test_agy_runipd_audit.py`) rendering `build_verifier_prompt(..., audit=True)` through both `agent_workflows/runners/oc.py::build_verifier_prompt` and `agent_workflows/runners/agy.py::build_verifier_prompt`. For each host, assert:
     - `'"diff_basis": "receipt|operator|none"'` is present in the rendered audit prompt.
     - `"lifecycle-commit"` is absent from the rendered audit prompt.
     - Parsing the pipe-delimited value of `"diff_basis"` from the rendered prompt yields the exact set `{runner_shared.AUDIT_BASIS_RECEIPT, runner_shared.AUDIT_BASIS_OPERATOR, runner_shared.AUDIT_BASIS_NONE}`.
  2. **Single-composer host delegation via behavioral spy (AC-8, R-12, R-13)**: add a behavioral test proving no host runner maintains an independent verifier prompt body or private fallback:
     - Assert module-level reference identity: `oc_runipd.runner_shared.build_verifier_prompt is runner_shared.build_verifier_prompt`, `agy_runipd.runner_shared.build_verifier_prompt is runner_shared.build_verifier_prompt`, and `kiro_runipd.runner_shared.build_verifier_prompt is runner_shared.build_verifier_prompt` (importing `kiro as kiro_runipd` from `agent_workflows.runners`).
     - Patch `runner_shared.build_verifier_prompt` with a recording spy returning `"SENTINEL-VERIFIER-PROMPT"` and invoke:
       - `oc_runipd.build_verifier_prompt(item, state, run_dir, plan_path)` (asserts `labels=runner_shared.OC_HOST_LABELS`, `audit=False`, `diff_basis=""`);
       - `oc_runipd.build_verifier_prompt(item, state, run_dir, plan_path, audit=True, diff_basis="HEAD~2")` (asserts `labels=runner_shared.OC_HOST_LABELS`, `audit=True`, `diff_basis="HEAD~2"`);
       - `agy_runipd.build_verifier_prompt(item, state, run_dir, plan_path)` (asserts `labels=runner_shared.AGY_HOST_LABELS`, `audit=False`, `diff_basis=""`);
       - `agy_runipd.build_verifier_prompt(item, state, run_dir, plan_path, audit=True, diff_basis="HEAD~2")` (asserts `labels=runner_shared.AGY_HOST_LABELS`, `audit=True`, `diff_basis="HEAD~2"`);
       - `kiro_runipd.build_verifier_prompt(item, state, run_dir, plan_path)` (asserts `labels=kiro_runipd.KIRO_HOST_LABELS`).
     - Assert every call returns `"SENTINEL-VERIFIER-PROMPT"` and forwards the exact expected arguments.
  3. **OpenCode in-run parity and verbatim shared-clause reuse (AC-7, AC-8, R-13, R-14)**: add behavioral assertions confirming:
     - `oc_runipd.build_verifier_prompt(item, state, run_dir, plan_path)` equals `oc_runipd.build_verifier_prompt(item, state, run_dir, plan_path, audit=False)` and equals `runner_shared.build_verifier_prompt(item, state, run_dir, plan_path, labels=runner_shared.OC_HOST_LABELS)`.
     - For both `OC_HOST_LABELS` and `AGY_HOST_LABELS`, the in-run (`audit=False`) and audit (`audit=True`) prompts contain verbatim the shared Requirements 2, 3, and 4 clauses (`2. **Evidence Table (E-* and V-*)**:`, `3. **Run and Verify Test Suite**:`, `4. **In-Scope Fixes**:`, the `aw commit <plan> -- <paths>` / `aw commit --no-plan -m <msg> -- <paths>` instruction, and `Never push.`), while `"Execution Outcome JSON:"` appears only in the in-run rendering and the R-2 plan-immutability prohibition and R-8 `aw backlog new` carrier obligation appear only in the audit rendering.
  4. Use observable behavioral assertions only. Do not inspect source files with `inspect`, `ast`, regex scans over `agent_workflows/`, or line counting (`GEMINI.md` Rule 6). Update the module docstring at the top of `tests/test_agy_runipd_audit.py` to list the restored AC-3 schema and AC-8 single-composer delegation coverage.
  - Depends on: E-01
  - Expected outcome: `tests/test_agy_runipd_audit.py` behaviorally verifies the `diff_basis` schema bijection (`receipt|operator|none` with no `lifecycle-commit`), single-composer delegation across `oc`, `agy`, and `kiro`, OpenCode in-run byte-identity parity, and verbatim shared-clause reuse between in-run and audit prompts without any source-inspection tests.
  - Execution state: performed

### Task group 3: Advance specification `88xer-zeq68` to `to-review`

- [x] E-03 Advance specification `88xer-zeq68` from `draft` to `to-review` via `aw specs set` and validate conformance.
  1. Run `aw specs set to-review 88xer-zeq68 --message "Advance spec 88xer-zeq68 from draft to to-review after removing undefined lifecycle-commit diff_basis and restoring AC-8 delegation tests (plan 27sum-pek43)" --yes --no-commit`.
  2. Confirm that `.aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md` is relocated to `.aw/records/specs/to-review/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md` with front-matter mirror `status: to-review` and that `.aw/records/meta/88xer-zeq68.jsonl` records the `draft -> to-review` transition.
  3. Run `aw specs check 88xer-zeq68` and verify exit code 0 (`all specs conform`).
  4. Do not run `/spec-review`, do not advance `88xer-zeq68` to `reviewed`, `approved`, `implementing`, or `implemented`, and never pass `--by-human` or forge human approval.
  - Depends on: E-02
  - Expected outcome: specification `88xer-zeq68` resides under `.aw/records/specs/to-review/` with `status: to-review` in both its front-matter mirror and `.aw/records/meta/88xer-zeq68.jsonl`, and `aw specs check 88xer-zeq68` passes with exit code 0.
  - Execution state: performed

### Task group 4: Validate and commit path-scoped changes

- [x] E-04 Run targeted and full test verification, spec and repository conformance checks, and leak sanitization, then commit strictly the scoped files through `aw commit`.
  1. Run `python3 -m pytest tests/test_agy_runipd_audit.py tests/test_runner_bare_verb_shim.py tests/test_oc_runipd.py` and confirm zero failures.
  2. Run the full test suite bare via `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`) and confirm zero failures.
  3. Run `aw specs check 88xer-zeq68`, `aw check all --agent`, and `aw sanitize --agent`, confirming exit code 0 on `aw specs check`, `"error": 0` in `findings_by_severity` with zero findings on `27sum-pek43`, `88xer-zeq68`, or `tests/test_agy_runipd_audit.py` and zero new findings on `agent_workflows/runner_shared.py` in `aw check all --agent` (the two pre-existing unrelated `info` `check.source-test-citation-dangling` diagnostics in `agent_workflows/runner_shared.py` for historical comments citing `tests/test_orchestrator_probe_cache.py` and `tests/test_suite_baseline.py` are outside scope and expected to remain unchanged, and `aw check all --agent` may exit 1 solely on pre-existing unrelated warnings such as `check.system-layout-missing`), and `outcome: clean` (`findings: 0`) in `aw sanitize --agent`.
  4. Verify `git status --short` contains only the scoped files and this plan file, then commit via `aw commit 27sum-pek43 -- agent_workflows/runner_shared.py tests/test_agy_runipd_audit.py .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md .aw/records/specs/to-review/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md .aw/records/meta/88xer-zeq68.jsonl .aw/records/plans/pending/20261207-auditc8fix-01-27sum-pek43-fix-audit-diff-basis-restore-88xer-zeq68-ac-8-tests-advance.ipd.md` (never push).
  - Depends on: E-03
  - Expected outcome: targeted audit tests and the full test suite pass with zero failures, `aw specs check 88xer-zeq68` exits 0, `aw check all --agent` reports `"error": 0` with zero findings on `27sum-pek43`, `88xer-zeq68`, or `tests/test_agy_runipd_audit.py` and zero new findings on `agent_workflows/runner_shared.py`, `aw sanitize --agent` reports `outcome: clean` (`findings: 0`), and the commit contains only the declared scoped paths and this plan file.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::plan_audit_target` defines the exact three `diff_basis` constants `AUDIT_BASIS_RECEIPT` (`"receipt"`), `AUDIT_BASIS_OPERATOR` (`"operator"`), and `AUDIT_BASIS_NONE` (`"none"`) and never emits `"lifecycle-commit"`.
- `agent_workflows/runners/oc.py::build_verifier_prompt`, `agent_workflows/runners/agy.py::build_verifier_prompt`, and `agent_workflows/runners/kiro.py::build_verifier_prompt` are thin delegations to `agent_workflows/runner_shared.py::build_verifier_prompt` passing `OC_HOST_LABELS`, `AGY_HOST_LABELS`, and `KIRO_HOST_LABELS` respectively. The legacy paths `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` no longer exist; host runners live under `agent_workflows/runners/`.
- `agent_workflows/lifecycle_dirs.py::LIFECYCLE_SUBDIRS["specs"]` includes `"to-review"`, and `agent_workflows/record_placement.py::resolve_transition_path` relocates a spec on `draft -> to-review` from `.aw/records/specs/draft/` to `.aw/records/specs/to-review/` while `agent_workflows/status_set.py::run_set_command` appends the transition event to `.aw/records/meta/<id6>.jsonl`.
- `agent_workflows/ipd_lifecycle.py::_scope_match` matches both the `draft/` and `to-review/` spec paths against the glob pattern `.aw/records/specs/**/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md`.
- Tests must verify observable behavior, outputs, exit codes, and side effects; tests must never inspect source files using `inspect`, `ast`, regex scans over package source, or line counting (`GEMINI.md` Rule 6).
- Run the full test suite bare with `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`). Commit only through `aw commit <plan-id> -- <paths>`.

## Findings

| Finding | Source checked | Observed state on `main` | Impact on this plan |
|---|---|---|---|
| `52hoh-kes43` already restored AC-3, AC-4, AC-6, and AC-7 tests and updated `Implemented-by` on `88xer-zeq68` | `tests/test_agy_runipd_audit.py`, `tests/test_runner_bare_verb_shim.py`, `.aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md`, `aw show 52hoh-kes43 --history` | `tests/test_agy_runipd_audit.py` already passes (`18 passed` with `tests/test_runner_bare_verb_shim.py`) and covers AC-1 through AC-7, AC-9, and AC-10; `88xer-zeq68` `## Implemented-by` already cites executed `35zuz-baj30` and `52hoh-kes43`. | Do not re-author already-restored tests or edit `Implemented-by` on `88xer-zeq68`. |
| Undefined `lifecycle-commit` value remains in audit prompt schema and docstring | `agent_workflows/runner_shared.py::_build_audit_prompt`, `agent_workflows/runner_shared.py::build_verifier_prompt`, `agent_workflows/runner_shared.py::plan_audit_target` | `_build_audit_prompt` advertises `"diff_basis": "receipt|lifecycle-commit|operator|none"` and `build_verifier_prompt`'s docstring lists `the plan's lifecycle commit`, whereas `plan_audit_target` produces only `operator`, `receipt`, or `none` (matching `88xer-zeq68` R-4 and AC-3). No test currently rejects `lifecycle-commit` in the prompt. | Remove `lifecycle-commit` and the stale docstring phrase in `E-01`, and add a schema-bijection behavioral test in `E-02`. |
| AC-8 single-composer delegation and shared-clause reuse lack test coverage | `tests/test_agy_runipd_audit.py`, `git show 19313eed7~1:tests/test_standalone_verify.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py` | No existing test spies on `runner_shared.build_verifier_prompt` to prove `oc`, `agy`, and `kiro` wrappers delegate without private prompt bodies, tests `oc.build_verifier_prompt` in-run parity, or verifies verbatim reuse of Requirements 2, 3, and 4 across in-run and audit prompts. The deleted `test_no_second_composer_exists_in_the_package` scanned source files with regex, which is prohibited by `GEMINI.md` Rule 6. | Restore AC-8 coverage in `E-02` using behavioral spy-delegation, module-identity, and prompt-output assertions only (zero source-inspection tests). |
| Spec `88xer-zeq68` is still `draft` and passes `aw specs check` | `aw specs check 88xer-zeq68`, `aw specs set to-review 88xer-zeq68 --dry-run` | `88xer-zeq68` sits in `.aw/records/specs/draft/` with `status: draft`; `aw specs check 88xer-zeq68` reports `all specs conform`, and `aw specs set to-review` cleanly plans `draft -> to-review` with relocation to `.aw/records/specs/to-review/`. | Advance `88xer-zeq68` to `to-review` in `E-03`; stop there and do not run `/spec-review` or forge human approval. |

### `diff_basis` resolution and prompt schema contract (`agent_workflows/runner_shared.py`)

The flowchart below shows how `plan_audit_target` resolves `diff_basis` and feeds `_build_audit_prompt`, confirming that only `operator`, `receipt`, and `none` are produced and advertised (`lifecycle-commit` is excluded). The text in `E-01` and `E-02` is normative.

```mermaid
flowchart TD
    A["plan_audit_target(repo, id6, base)"] --> B{"Operator supplied --base?"}
    B -->|Yes| C["basis = operator (AUDIT_BASIS_OPERATOR)"]
    B -->|No| D{"Surviving begin receipt has base_head?"}
    D -->|Yes| E["basis = receipt (AUDIT_BASIS_RECEIPT)"]
    D -->|No| F["basis = none (AUDIT_BASIS_NONE)"]
    C --> G["_build_audit_prompt advertises diff_basis: receipt|operator|none"]
    E --> G
    F --> G
```

### Specification `88xer-zeq68` lifecycle boundary

The state diagram below marks the exact transition performed by this plan (`draft` to `to-review` in `E-03`) versus downstream review, human approval, and implementation transitions that remain out of scope. The text in `E-03` and `## Deferred / out of scope (with reason)` is normative.

```mermaid
stateDiagram-v2
    state "to-review" as to_review
    [*] --> draft: current state on main
    draft --> to_review: E-03 (aw specs set to-review)
    to_review --> reviewed: out of scope (/spec-review)
    reviewed --> approved: out of scope (human approval only)
    approved --> implementing: out of scope (post-approval)
    implementing --> implemented: out of scope (post-execution closure)
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/runner_shared.py` (`E-01`)**: Change `"diff_basis": "receipt|lifecycle-commit|operator|none",` to `"diff_basis": "receipt|operator|none",` in `_build_audit_prompt` and remove `"the plan's lifecycle commit, "` from the `build_verifier_prompt` docstring while keeping the in-run (`audit=False`) prompt byte-identical.
2. **`tests/test_agy_runipd_audit.py` (`E-02`)**: Add behavioral tests verifying (a) `"diff_basis": "receipt|operator|none"` schema bijection and absence of `"lifecycle-commit"` on both `oc` and `agy` audit prompts, (b) single-composer delegation via spy substitution on `runner_shared.build_verifier_prompt` across `oc`, `agy`, and `kiro` wrappers plus `runner_shared.build_verifier_prompt` reference identity, (c) `oc.build_verifier_prompt` in-run byte-identity parity, and (d) verbatim reuse of Requirements 2, 3, and 4 across in-run and audit prompts on both hosts; update the module docstring.
3. **`.aw/records/specs/**/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md` and `.aw/records/meta/88xer-zeq68.jsonl` (`E-03`)**: Run `aw specs set to-review 88xer-zeq68 --yes --no-commit` to relocate the spec from `draft/` to `to-review/`, update its status mirror and metadata log, and verify via `aw specs check 88xer-zeq68`.
4. **Validation and commit (`E-04`)**: Run targeted pytest, bare full `python3 -m pytest` (or `aw suite`), `aw specs check 88xer-zeq68`, `aw check all --agent`, and `aw sanitize --agent`, then commit strictly the scoped paths through `aw commit 27sum-pek43`.

## Deferred / out of scope (with reason)

- Advancing specification `88xer-zeq68` beyond `to-review` (`reviewed`, `approved`, `implementing`, `implemented`) and closing backlog item `57xug-bur81` from `graduated` to `done`: `to-review -> reviewed` requires a separate `/spec-review` record attestation, `reviewed -> approved` is a human-only approval gate (an agent must never forge human approval), and `implemented` requires citing executed plan evidence after approval; `57xug-bur81` remains `graduated` until `88xer-zeq68` completes that walk.
  - Carrier-Declined: Downstream spec review, human approval, and post-approval closure follow the repository's standard spec lifecycle (`/spec-review` and human approval), not an automated code plan.
- Re-implementing tests for `88xer-zeq68` AC-1, AC-2, AC-4, AC-5, AC-6, AC-9, or AC-10, or updating `Implemented-by` on `88xer-zeq68`: already completed on `main` by executed plan `52hoh-kes43` and existing `tests/test_agy_runipd_audit.py` and `tests/test_runner_bare_verb_shim.py`.
  - Carrier-Declined: Already implemented and passing on `main`; duplicating existing assertions adds noise without new coverage.
- Re-creating deleted `tests/test_standalone_verify.py` or restoring its regex source scan (`test_no_second_composer_exists_in_the_package`): `tests/test_agy_runipd_audit.py` already owns standalone audit behavioral tests, and regex scanning over `agent_workflows/*.py` violates `GEMINI.md` Rule 6 (no code-pinning source-inspection tests).
  - Carrier-Declined: No spec or test requires the deleted filename, and behavioral spy-delegation tests verify AC-8 without violating the no-source-inspection testing rule.
- Extending `agent_workflows/runners/kiro.py::build_verifier_prompt` with `audit` / `diff_basis` keyword parameters: Kiro audit support is outside specification `88xer-zeq68` (which governs `aw oc run audit` and `aw agy run audit`) and outside backlog item `57xug-bur81`.
  - Carrier-Declined: Out of scope for spec `88xer-zeq68` and backlog item `57xug-bur81`; `E-02` tests Kiro's existing in-run delegation without modifying `agent_workflows/runners/kiro.py`.
- Updating `CHANGELOG.md`: removing an unproduced prompt schema token, adding internal regression tests, and transitioning a spec to `to-review` introduce no user-facing command-line interface (CLI) contract change.
  - Carrier-Declined: Internal follow-up work does not warrant a user-facing changelog entry.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only `agent_workflows/runner_shared.py`, `tests/test_agy_runipd_audit.py`, `.aw/records/specs/**/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md`, and `.aw/records/meta/88xer-zeq68.jsonl` (plus this plan file during execution).
- Under-scope: none. Every remaining gap from backlog item `57xug-bur81` and operator scoping instructions (removing `lifecycle-commit` in `runner_shared.py`, closing the AC-3 prompt-schema and AC-8 single-composer delegation test gaps in `tests/test_agy_runipd_audit.py`, and advancing spec `88xer-zeq68` to `to-review`) is explicitly implemented and validated.

## Required tests / validation

1. Targeted audit suite: `python3 -m pytest tests/test_agy_runipd_audit.py tests/test_runner_bare_verb_shim.py tests/test_oc_runipd.py` (0 failures).
2. Full test suite: bare `python3 -m pytest` (or `aw suite`; never pass `-n0`, extra `-q`, or `-p no:randomly`) (0 failures).
3. Spec conformance check: `aw specs check 88xer-zeq68` (exit code 0, `all specs conform`).
4. Repository conformance and leak checks: `aw check all --agent` (`"error": 0` in `findings_by_severity`, zero findings on `27sum-pek43`, `88xer-zeq68`, or `tests/test_agy_runipd_audit.py`, and zero new findings on `agent_workflows/runner_shared.py`, leaving the two pre-existing unrelated `info` `check.source-test-citation-dangling` diagnostics on historical comments citing `tests/test_orchestrator_probe_cache.py` and `tests/test_suite_baseline.py` unchanged) and `aw sanitize --agent` (`outcome: clean`, `findings: 0`).

## Spec / documentation sync

Specification `88xer-zeq68` is advanced from `draft` to `to-review` in `E-03` via `aw specs set to-review 88xer-zeq68 --yes --no-commit`, relocating `.aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md` to `.aw/records/specs/to-review/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md` and updating `.aw/records/meta/88xer-zeq68.jsonl`. `E-03` intentionally leaves `88xer-zeq68`'s body text unedited during this `draft -> to-review` transition (`Implemented-by` was already updated by `52hoh-kes43`, and legacy `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` path citations in R-10 are left for downstream `/spec-review`). No user-facing documentation changes.

## Open questions

### OQ-01: How should AC-8 ("Exactly one `build_verifier_prompt` body exists in `agent_workflows/`, with the two host functions as delegations") be tested without violating `GEMINI.md` Rule 6?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved from repository policy (`GEMINI.md` Rule 6) and code inspection (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runner_shared.py`). Replacing the deleted source-regex test with behavioral spy substitution on `runner_shared.build_verifier_prompt`, module-reference identity assertions, OpenCode in-run parity, and verbatim shared-clause reuse assertions proves runtime delegation and single-composer ownership without inspecting source files with `inspect`, `ast`, regex, or line counting.

### OQ-02: Should the new tests live in `tests/test_agy_runipd_audit.py` or a recreated `tests/test_standalone_verify.py`?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: Resolved from repository evidence as `tests/test_agy_runipd_audit.py`. Executed plan `52hoh-kes43` already consolidated dual-host audit behavioral tests (both Antigravity and OpenCode parity) into `tests/test_agy_runipd_audit.py`, and no specification, test, or production module requires recreating the file deleted in commit `19313eed7`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/runner_shared.py` showing `_build_audit_prompt` updated from `"diff_basis": "receipt|lifecycle-commit|operator|none",` to `"diff_basis": "receipt|operator|none",` and the `build_verifier_prompt` docstring removing `"the plan's lifecycle commit, "` with zero changes to the `audit=False` in-run rendering; plus pasted output of `git grep -n "lifecycle-commit" agent_workflows/runner_shared.py` returning zero matches.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index 088465509..f053254bc 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -43444,10 +43444,10 @@ def build_verifier_prompt(
         here side by side rather than in a divergent copy.

         ``diff_basis`` is a one-line, operator-facing description of what the auditor may diff against
    -    (a surviving begin receipt's base, the plan's lifecycle commit, an operator-supplied revision, or
    -    nothing). It is stated rather than inferred because a verdict computed with NO historical base
    -    means something narrower than one computed with the real base, and the reader has to be told
    -    which they are holding (E-02). Ignored unless ``audit`` is set.
    +    (a surviving begin receipt's base, an operator-supplied revision, or nothing). It is stated
    +    rather than inferred because a verdict computed with NO historical base means something
    +    narrower than one computed with the real base, and the reader has to be told which they are
    +    holding (E-02). Ignored unless ``audit`` is set.

         THE LIFECYCLE-ROLE NOTICE REACHES THIS PROMPT TOO (roleadv-01 `36res-fev61` E-03), from the SAME
         constant and under the SAME ownership gate as the execute prompt. This prompt never MISLED the
    @@ -43631,7 +43631,7 @@ report honestly, including when the honest answer is that you cannot tell.
          "evidence": [],
          "tests_run": [],
          "corrections_made": [],
    -     "diff_basis": "receipt|lifecycle-commit|operator|none",
    +     "diff_basis": "receipt|operator|none",
          "findings_filed": []
        }}
    ```
    `git grep -n "lifecycle-commit" agent_workflows/runner_shared.py` -> exit code 1 (0 matches).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff tests/test_agy_runipd_audit.py` confirming behavioral tests for (a) `"diff_basis": "receipt|operator|none"` schema bijection and absence of `"lifecycle-commit"` on both `oc` and `agy` audit prompts, (b) single-composer delegation spy assertions across `oc`, `agy`, and `kiro` plus `runner_shared.build_verifier_prompt` reference identity, (c) `oc.build_verifier_prompt` in-run byte-identity parity, (d) verbatim shared-clause reuse (Requirements 2, 3, 4 including `aw commit` and `Never push.`) on both hosts, and zero `inspect`/`ast`/source-regex assertions; plus pasted output of `python3 -m pytest tests/test_agy_runipd_audit.py -vv` showing every existing and new test passing.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_agy_runipd_audit.py b/tests/test_agy_runipd_audit.py
    index e5ffe39d9..4e84ab9e4 100644
    --- a/tests/test_agy_runipd_audit.py
    +++ b/tests/test_agy_runipd_audit.py
    @@ -1,9 +1,10 @@
    -"""Behavioral tests for `aw agy run audit` and shared audit-runner parity (52hoh-kes43).
    +"""Behavioral tests for `aw agy run audit` and shared audit-runner parity (52hoh-kes43, 27sum-pek43).

     Covers:
     1. End-to-end Antigravity audit persistence (`state.json`, verdict JSON, exit 0, plan byte-identity).
     2. Worktree isolation default, preservation on exit, `--no-isolate-worktree`, and allocation-failure refusal.
    -3. Diff basis precedence (`--base` operator > surviving begin-receipt `base_head` > `none`).
    +3. Diff basis precedence (`--base` operator > surviving begin-receipt `base_head` > `none`) and
    +   audit prompt `diff_basis` schema bijection (`receipt|operator|none`, AC-3).
     4. Missing-verdict handling (exit 1, `status="no-verdict"`).
     5. `AGY_HOST_LABELS` audit prompt content, in-run byte-identity, and `TELEMETRY_PHASE_VALIDATE`.
     6. Same-second run-directory collision handling.
    @@ -11,6 +12,8 @@ Covers:
        `agy_models.resolve_agy_default_model()` fallback, and `run_agy_turn` `--model` argv propagation.
     8. CLI dispatch via `aw agy run audit`, `aw antigravity run audit`, and `aw agy runipd audit`.
     9. OpenCode characterization parity and monkeypatch-seam preservation through `runner_shared`.
    +10. Single-composer verifier prompt delegation across `oc`, `agy`, and `kiro`, OpenCode in-run
    +    byte-identity parity, and verbatim shared-clause reuse between in-run and audit prompts (AC-7, AC-8).
     """

     from __future__ import annotations
    @@ -34,7 +37,11 @@ from agent_workflows import (
         runner_profiles,
         runner_shared,
     )
    -from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
    +from agent_workflows.runners import (
    +    agy as agy_runipd,
    +    kiro as kiro_runipd,
    +    oc as oc_runipd,
    +)
     from tests.record_builder import RecordBuilder
     from tests.support import init_repo

    @@ -946,5 +953,212 @@ class OcAuditDelegationParityTests(unittest.TestCase):
             self.assertTrue(lc["state"]["options"]["auto"])


    +class AuditPromptSchemaAndSingleComposerTests(unittest.TestCase):
    +    """Behavioral tests for spec 88xer-zeq68 AC-3 schema bijection and AC-8 single composer."""
    +
    +    def setUp(self):
    +        self.tmp_dir = tempfile.TemporaryDirectory()
    +        self.repo = Path(self.tmp_dir.name)
    +        self.plan_path = _init_repo_with_executed_plan(
    +            self.repo, setid="reverify", id6="ex0003"
    +        )
    +        self.run_dir = self.repo / ".aw" / "records" / "runs" / "run-single-composer"
    +        self.run_dir.mkdir(parents=True, exist_ok=True)
    +        self.item = {"position": 1, "id6": "ex0003", "setid": "reverify"}
    +        self.state = {
    +            "run_id": "run-single-composer",
    +            "options": {"self_finalize": True},
    +        }
    +
    +    def tearDown(self):
    +        self.tmp_dir.cleanup()
    +
    +    def test_audit_prompt_diff_basis_schema_bijection_on_oc_and_agy(self):
    +        expected_values = {
    +            runner_shared.AUDIT_BASIS_RECEIPT,
    +            runner_shared.AUDIT_BASIS_OPERATOR,
    +            runner_shared.AUDIT_BASIS_NONE,
    +        }
    +        for host_name, build_fn in (
    +            ("oc", oc_runipd.build_verifier_prompt),
    +            ("agy", agy_runipd.build_verifier_prompt),
    +        ):
    +            with self.subTest(host=host_name):
    +                rendered = build_fn(
    +                    self.item,
    +                    self.state,
    +                    self.run_dir,
    +                    self.plan_path,
    +                    audit=True,
    +                )
    +                self.assertIn('"diff_basis": "receipt|operator|none"', rendered)
    +                self.assertNotIn("lifecycle-commit", rendered)
    +
    +                diff_basis_lines = [
    +                    line.strip()
    +                    for line in rendered.splitlines()
    +                    if '"diff_basis":' in line
    +                ]
    +                self.assertEqual(len(diff_basis_lines), 1)
    +                raw_key, raw_value = diff_basis_lines[0].rstrip(",").split(":", 1)
    +                self.assertEqual(json.loads(raw_key), "diff_basis")
    +                tokens = json.loads(raw_value).split("|")
    +                self.assertEqual(len(tokens), len(expected_values))
    +                self.assertEqual(set(tokens), expected_values)
    +
    +    def test_single_composer_host_delegation_across_oc_agy_and_kiro(self):
    +        self.assertIs(
    +            oc_runipd.runner_shared.build_verifier_prompt,
    +            runner_shared.build_verifier_prompt,
    +        )
    +        self.assertIs(
    +            agy_runipd.runner_shared.build_verifier_prompt,
    +            runner_shared.build_verifier_prompt,
    +        )
    +        self.assertIs(
    +            kiro_runipd.runner_shared.build_verifier_prompt,
    +            runner_shared.build_verifier_prompt,
    +        )
    +
    +        recorded: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    +
    +        def _spy(*args: Any, **kwargs: Any) -> str:
    +            recorded.append((args, kwargs))
    +            return "SENTINEL-VERIFIER-PROMPT"
    +
    +        expected_pos = (self.item, self.state, self.run_dir, self.plan_path)
    +        with mock.patch.object(
    +            runner_shared, "build_verifier_prompt", side_effect=_spy
    +        ):
    +            results = [
    +                oc_runipd.build_verifier_prompt(*expected_pos),
    +                oc_runipd.build_verifier_prompt(
    +                    *expected_pos, audit=True, diff_basis="HEAD~2"
    +                ),
    +                agy_runipd.build_verifier_prompt(*expected_pos),
    +                agy_runipd.build_verifier_prompt(
    +                    *expected_pos, audit=True, diff_basis="HEAD~2"
    +                ),
    +                kiro_runipd.build_verifier_prompt(*expected_pos),
    +            ]
    +
    +        self.assertEqual(results, ["SENTINEL-VERIFIER-PROMPT"] * 5)
    +        self.assertEqual(
    +            recorded,
    +            [
    +                (
    +                    expected_pos,
    +                    {
    +                        "labels": runner_shared.OC_HOST_LABELS,
    +                        "audit": False,
    +                        "diff_basis": "",
    +                    },
    +                ),
    +                (
    +                    expected_pos,
    +                    {
    +                        "labels": runner_shared.OC_HOST_LABELS,
    +                        "audit": True,
    +                        "diff_basis": "HEAD~2",
    +                    },
    +                ),
    +                (
    +                    expected_pos,
    +                    {
    +                        "labels": runner_shared.AGY_HOST_LABELS,
    +                        "audit": False,
    +                        "diff_basis": "",
    +                    },
    +                ),
    +                (
    +                    expected_pos,
    +                    {
    +                        "labels": runner_shared.AGY_HOST_LABELS,
    +                        "audit": True,
    +                        "diff_basis": "HEAD~2",
    +                    },
    +                ),
    +                (
    +                    expected_pos,
    +                    {"labels": kiro_runipd.KIRO_HOST_LABELS},
    +                ),
    +            ],
    +        )
    +
    +    def test_oc_in_run_parity_and_verbatim_shared_clause_reuse_on_both_hosts(self):
    +        oc_default = oc_runipd.build_verifier_prompt(
    +            self.item, self.state, self.run_dir, self.plan_path
    +        )
    +        oc_explicit_false = oc_runipd.build_verifier_prompt(
    +            self.item, self.state, self.run_dir, self.plan_path, audit=False
    +        )
    +        oc_shared = runner_shared.build_verifier_prompt(
    +            self.item,
    +            self.state,
    +            self.run_dir,
    +            self.plan_path,
    +            labels=runner_shared.OC_HOST_LABELS,
    +        )
    +        self.assertEqual(oc_default, oc_explicit_false)
    +        self.assertEqual(oc_default, oc_shared)
    +
    +        start_marker = "2. **Evidence Table (E-* and V-*)**:"
    +        end_marker = "\n\n5. **Write "
    +        r2_prohibition = (
    +            "Do NOT edit, re-status, move, or add any commit to the plan file itself"
    +        )
    +
    +        for host_name, labels in (
    +            ("oc", runner_shared.OC_HOST_LABELS),
    +            ("agy", runner_shared.AGY_HOST_LABELS),
    +        ):
    +            with self.subTest(host=host_name):
    +                in_run = runner_shared.build_verifier_prompt(
    +                    self.item,
    +                    self.state,
    +                    self.run_dir,
    +                    self.plan_path,
    +                    labels=labels,
    +                    audit=False,
    +                )
    +                audit = runner_shared.build_verifier_prompt(
    +                    self.item,
    +                    self.state,
    +                    self.run_dir,
    +                    self.plan_path,
    +                    labels=labels,
    +                    audit=True,
    +                )
    +
    +                in_run_start = in_run.index(start_marker)
    +                in_run_end = in_run.index(end_marker, in_run_start)
    +                audit_start = audit.index(start_marker)
    +                audit_end = audit.index(end_marker, audit_start)
    +
    +                in_run_shared_block = in_run[in_run_start:in_run_end]
    +                audit_shared_block = audit[audit_start:audit_end]
    +                self.assertEqual(in_run_shared_block, audit_shared_block)
    +
    +                for clause in (
    +                    "2. **Evidence Table (E-* and V-*)**:",
    +                    "3. **Run and Verify Test Suite**:",
    +                    "4. **In-Scope Fixes**:",
    +                    "aw commit <plan> -- <paths>",
    +                    "aw commit --no-plan -m <msg> -- <paths>",
    +                    "Never push.",
    +                ):
    +                    self.assertIn(clause, in_run_shared_block)
    +                    self.assertIn(clause, audit_shared_block)
    +
    +                self.assertIn("Execution Outcome JSON:", in_run)
    +                self.assertNotIn("Execution Outcome JSON:", audit)
    +
    +                self.assertNotIn(r2_prohibition, in_run)
    +                self.assertIn(r2_prohibition, audit)
    +
    +                self.assertNotIn("aw backlog new", in_run)
    +                self.assertIn("aw backlog new", audit)
    ```
    `python3 -m pytest tests/test_agy_runipd_audit.py -vv` (exit 0):
    ```text
    6 workers [17 items]
    [gw2] [  5%] PASSED tests/test_agy_runipd_audit.py::AgyAuditLaunchOptionsTests::test_resolves_agy_verify_with_profile_override
    [gw4] [ 11%] PASSED tests/test_agy_runipd_audit.py::AuditPromptSchemaAndSingleComposerTests::test_single_composer_host_delegation_across_oc_agy_and_kiro
    [gw2] [ 17%] PASSED tests/test_agy_runipd_audit.py::AgyAuditLaunchOptionsTests::test_falls_back_to_agy_models_default_and_passes_model_flag_to_run_agy_turn
    [gw2] [ 23%] PASSED tests/test_agy_runipd_audit.py::AgyAuditLaunchOptionsTests::test_cross_runner_roles_verify_falls_back_to_agy_default_profile
    [gw2] [ 29%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_agy_audit_prompt_labels_prohibitions_and_in_run_byte_identity
    [gw0] [ 35%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_worktree_relative_verdict_fallback_is_loaded
    [gw1] [ 41%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_diff_basis_precedence_operator_over_receipt_over_none
    [gw0] [ 47%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_missing_verdict_exits_one_and_marks_no_verdict
    [gw2] [ 52%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_no_isolate_worktree_runs_with_work_dir_none
    [gw2] [ 58%] PASSED tests/test_agy_runipd_audit.py::AuditPromptSchemaAndSingleComposerTests::test_audit_prompt_diff_basis_schema_bijection_on_oc_and_agy
    [gw1] [ 64%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_cli_dispatch_spellings_reach_agy_audit
    [gw5] [ 70%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_worktree_allocation_failure_refuses_without_launching_turn
    [gw4] [ 76%] PASSED tests/test_agy_runipd_audit.py::OcAuditDelegationParityTests::test_oc_handle_audit_delegates_to_runner_shared_and_preserves_monkeypatch_seams
    [gw4] [ 82%] PASSED tests/test_agy_runipd_audit.py::AgyAuditLaunchOptionsTests::test_cross_runner_defaults_verify_with_falls_back_to_agy_default_profile
    [gw3] [ 88%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_valid_executed_plan_audit_persists_state_verdict_and_preserves_plan_and_lane
    [gw3] [ 94%] PASSED tests/test_agy_runipd_audit.py::AuditPromptSchemaAndSingleComposerTests::test_oc_in_run_parity_and_verbatim_shared_clause_reuse_on_both_hosts
    [gw5] [100%] PASSED tests/test_agy_runipd_audit.py::AgyRunAuditBehaviorTests::test_two_consecutive_audits_within_one_second_mint_distinct_run_dirs
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 17 passed in 2.43s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the actual output of `aw specs set to-review 88xer-zeq68 --message ... --yes --no-commit` (exercising `agent_workflows/specs.py::run_set` -> `agent_workflows/status_set.py::run_set_command` in `E-03`), `aw show 88xer-zeq68 --history` showing the `draft -> to-review` transition and zero `--by-human` or post-`to-review` transitions, `git status --short .aw/records/specs/ .aw/records/meta/88xer-zeq68.jsonl` showing relocation from `draft/` to `to-review/`, and `aw specs check 88xer-zeq68` exiting 0 (`all specs conform`).
  - Observed evidence:
    ```text
    $ aw specs set to-review 88xer-zeq68 --message "Advance spec 88xer-zeq68 from draft to to-review after removing undefined lifecycle-commit diff_basis and restoring AC-8 delegation tests (plan 27sum-pek43)" --yes --no-commit
    -    spec        20260920-posthocaudit-01-88xer-zeq68  draft → ◔  to-review

    $ aw show 88xer-zeq68 --history
    == specs/to-review/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md (88xer-zeq68, status to-review)
     seq  at                         op          detail
       ...
       6  2026-12-04T21:12:01.461085+00:00  note        aw specs  Updated R-10, Section 10 AC-9, and Implemented-by for dual-host audit support via runner_shared.handle_audit_command (plan 52hoh-kes43)
       7  2026-12-07T20:31:28.905408+00:00  transition  draft -> to-review  aw set  Advance spec 88xer-zeq68 from draft to to-review after removing undefined lifecycle-commit diff_basis and restoring AC-8 delegation tests (plan 27sum-pek43)

    $ git status --short .aw/records/specs/ .aw/records/meta/88xer-zeq68.jsonl
     M .aw/records/meta/88xer-zeq68.jsonl
    RM .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md -> .aw/records/specs/to-review/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md

    $ aw specs check 88xer-zeq68
    aw specs check: all specs conform. 1 specs checked.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the actual outputs of `python3 -m pytest tests/test_agy_runipd_audit.py tests/test_runner_bare_verb_shim.py tests/test_oc_runipd.py` (0 failures), bare `python3 -m pytest` or `aw suite` (pass summary, 0 failures), `aw specs check 88xer-zeq68` (exit 0), `aw check all --agent` (`"error": 0` in `findings_by_severity`, zero findings on `27sum-pek43`, `88xer-zeq68`, or `tests/test_agy_runipd_audit.py`, and zero new findings on `agent_workflows/runner_shared.py`, with only the two pre-existing unrelated `info` `check.source-test-citation-dangling` diagnostics on historical comments citing `tests/test_orchestrator_probe_cache.py` and `tests/test_suite_baseline.py` unchanged), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short` before commit, and the `aw commit 27sum-pek43` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_agy_runipd_audit.py tests/test_runner_bare_verb_shim.py tests/test_oc_runipd.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    200 passed in 20.20s

    $ aw suite
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3919 passed, 1 skipped, 11 warnings in 77.31s (0:01:17)

    $ aw specs check 88xer-zeq68
    aw specs check: all specs conform. 1 specs checked.

    $ aw check all --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":1,"info":47},"evidence":["inventory","rules"],...}
    (0 findings on 27sum-pek43, 88xer-zeq68, or tests/test_agy_runipd_audit.py; only the two pre-existing info diagnostics agent_workflows/runner_shared.py:18742 and agent_workflows/runner_shared.py:39092 remain on runner_shared.py; 1 pre-existing warning on .aw/system/layout.json check.system-layout-missing)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11494,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git status --short (before commit)
     M .aw/records/meta/88xer-zeq68.jsonl
     M .aw/records/plans/pending/20261207-auditc8fix-01-27sum-pek43-fix-audit-diff-basis-restore-88xer-zeq68-ac-8-tests-advance.ipd.md
    RM .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md -> .aw/records/specs/to-review/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md
     M agent_workflows/runner_shared.py
     M tests/test_agy_runipd_audit.py
    ```
    `aw commit 27sum-pek43`: `aw commit: committed 6 path(s): dd008803d5a63600e737b034ce136ae335b4755e`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/27sum-pek43.jsonl`): only `agent_workflows/runner_shared.py`, `tests/test_agy_runipd_audit.py`, `.aw/records/specs/**/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md`, and `.aw/records/meta/88xer-zeq68.jsonl`, plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Never forge human approval (`--by-human`) or advance specification `88xer-zeq68` past `to-review`. Commit only through `aw commit 27sum-pek43 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 27sum-pek43 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
