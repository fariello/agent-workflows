---
id: 99caw-gin82
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99caw-gin82.jsonl; use `aw show 99caw-gin82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix lifecycle finalize/begin, OQ v2 bypass, receipt regex, and sync rollback bugs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix five verified bugs in `ipd_lifecycle.py`, `open_questions.py`, `ipd_schema.py`, and `ipd_authoring.py` (`BUG-02`, `BUG-09`, `BUG-10`, `BUG-11`, `BUG-12` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    B["ipd_lifecycle.begin"] --> S["Filter severity not in ('warning', 'info')"]
    F["ipd_lifecycle._finalize_precheck_impl"] --> FP["Subtract foreign_only_paths when scope_paths is empty"]
    OQ["open_questions.unified_open_questions"] --> Q503["Inspect raw legacy Markdown entries when enforce_v2=True"]
    R["ipd_schema.parse_action_receipt_tokens"] --> Mask["Mask cmd: regex tokens and tighten drive-prefix regex"]
    SY["ipd_authoring.run_sync"] --> RB["Restore original markdown if watermark append fails"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Lifecycle gate fixes

- [ ] E-01 Fix `BUG-02` and `BUG-09` in `agent_workflows/ipd_lifecycle.py`: in `begin()`, change `getattr(d, "severity", "error") == "error"` to `getattr(d, "severity", "") not in ("warning", "info")` so unenriched `Drift` errors (including `check.ipd-dependency-findings-blocked`) fail `begin`; and in `_finalize_precheck_impl()`, subtract `foreign_only_paths = set(trailered.foreign_paths) - set(trailered.paths)` from `committed_owned` so grandfathered `scope_paths=[]` plans do not fail `RUN-COMMIT-CONTENTS` on another plan's trailered commit.
  - Depends on: none
  - Expected outcome: Unenriched dependency errors stop `begin()`, and grandfathered `scope_paths=[]` plans pass `RUN-COMMIT-CONTENTS` when a sibling plan committed a foreign path.
  - Action receipt:
  - Execution state: pending

### Task group 2: Open questions v2, receipt parsing, and sync atomicity

- [ ] E-02 Fix `BUG-10` in `agent_workflows/open_questions.py::unified_open_questions`: ensure post-cutover `enforce_v2=True` checks still see raw legacy Markdown `### OQ-*` blocks (and non-human legacy owners) even when a `v2` event with the same `qid` exists in `meta/<id>.jsonl`.
  - Depends on: none
  - Expected outcome: A post-cutover plan carrying both a `v2` `OQ-01` log entry and a legacy `### OQ-01:` Markdown block (including `- Owner: executor`) fails `IPD-Q503` in both `aw ipd lint` and `aw ipd set to-review`.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Fix `BUG-11` in `agent_workflows/ipd_schema.py::parse_action_receipt_tokens`: tighten `_WIN_DRIVE_PREFIX_RE` so non-drive labels like `E:01` and `a:b` are not flagged as Windows drive paths, and apply `_POSIX_ABS_PATH_RE` after masking inline `cmd:` regex tokens while continuing to reject real absolute POSIX/Windows path arguments.
  - Depends on: none
  - Expected outcome: `receipt:ev-1; E:01`, `cmd:echo a:b`, and `cmd:grep -E /foo/bar agent_workflows/x.py` validate cleanly while `/etc/passwd` and `C:\\foo\\bar` remain rejected.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix `BUG-12` in `agent_workflows/ipd_authoring.py::run_sync`: snapshot `original_text` before `_atomic_write(path, res.new_text)` in both the locked id-backfill branch and normal apply branch, and atomically restore `original_text` if `_meta.append` raises or returns `committed=False`.
  - Depends on: none
  - Expected outcome: A failed watermark append leaves the plan markdown unchanged on disk with no `highest_e_allocated` mismatch.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regression tests in `tests/test_ipd_lifecycle_bugs_bugaudit2.py` covering `BUG-02`, `BUG-09`, `BUG-10`, `BUG-11`, and `BUG-12`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: New regression suite, relevant existing lifecycle/OQ/receipt/sync tests, and `mypy` pass.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `artifact_core.Drift.severity` defaults to `""`, which means failing per `artifact_core.drift_exit_code`.
- `ipd_lifecycle._finalize_precheck_impl` already computes `trailered = _trailer_owned_committed_paths(repo_root, base_head, plan_id)` and subtracts `unknown_only_paths` when `scope_paths` is empty.
- Run tests bare with `python3 -m pytest`. Behavioral tests only.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-02 | Medium | Low (functionality) | QA, runner operator | `ipd_lifecycle.py::begin` (2716-2723) | `getattr(d, "severity", "error") == "error"` drops unenriched `Drift` errors. |
| BUG-09 | High | Low (functionality) | Maintainer, concurrent agent | `ipd_lifecycle.py::_finalize_precheck_impl` (5364-5384) | Grandfathered `scope_paths=[]` plans fail `RUN-COMMIT-CONTENTS` on sibling `AW-Item:` commits. |
| BUG-10 | Medium | Low-Medium (functionality) | Plan author, reviewer | `open_questions.py::unified_open_questions` (1138-1149) | `v2` entry replaces legacy Markdown entry before `IPD-Q503` runs. |
| BUG-11 | Medium | Low (functionality) | Executing agent, finalizer | `ipd_schema.py::parse_action_receipt_tokens` (2551-2556, 2738-2741) | Falsely rejects `E:01`, `cmd:echo a:b`, `cmd:grep -E /foo/bar`. |
| BUG-12 | Medium | Low-Medium (functionality) | Plan author, agent | `ipd_authoring.py::run_sync` (1749-1759, 1858-1869) | Leaves mutated markdown on disk if watermark `_meta.append` fails. |

## Proposed changes (ordered, validatable)

1. Fix `begin()` severity filtering and `_finalize_precheck_impl()` `foreign_only_paths` subtraction (E-01).
2. Preserve raw legacy Markdown visibility for post-cutover `IPD-Q503` enforcement (E-02).
3. Tighten drive-prefix detection and reorder `cmd:` masking before POSIX path detection (E-03).
4. Roll back plan markdown on watermark append failure in `run_sync` (E-04).
5. Add `tests/test_ipd_lifecycle_bugs_bugaudit2.py` (E-05).

## Deferred / out of scope (with reason)

- Keep `status_set.py` owned exclusively by Order 01 (`60hix-pos26`); keep `BUG-10` self-contained in `open_questions.py`.

## Scope check

- Over-scope: none.
- Under-scope: verify both the locked and non-locked branches of `run_sync`.

## Required tests / validation

- `python3 -m pytest tests/test_ipd_lifecycle_bugs_bugaudit2.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_authoring.py`
- `python3 -m mypy agent_workflows/ipd_lifecycle.py agent_workflows/open_questions.py agent_workflows/ipd_schema.py agent_workflows/ipd_authoring.py`

## Spec / documentation sync

- N/A with reason: restores intended behavior of existing contracts (`IPD-Q503`, `IPD-S409`, `IPD-S410`, `RUN-COMMIT-CONTENTS`, and `run_sync` watermark consistency).

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output showing `begin()` fails on unenriched `check.ipd-dependency-findings-blocked` and grandfathered `scope_paths=[]` finalize ignores a foreign `AW-Item:` commit.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output showing a post-cutover plan with both `v2` `OQ-01` and legacy `### OQ-01:` Markdown fails `IPD-Q503`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output confirming `receipt:ev-1; E:01`, `cmd:echo a:b`, and `cmd:grep -E /foo/bar agent_workflows/x.py` pass while `/etc/passwd` and `C:\\foo\\bar` fail.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output showing `run_sync --apply` exits 2 and restores original markdown when `_meta.append` returns `committed=False`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste full targeted pytest and `mypy` output showing 0 errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. Explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/ipd_lifecycle.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_authoring.py`, and `tests/test_ipd_lifecycle_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 99caw-gin82 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 99caw-gin82 --actor <agent/model> --message "<summary>" --apply`.
