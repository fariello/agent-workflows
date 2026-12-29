---
id: 29huc-saj30
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/29huc-saj30.jsonl; use `aw show 29huc-saj30`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Bind RUN-COMMIT-CONTENTS and retire RUN-COMMIT-GATEWAY in spec 76hik-sih74 4.2

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Bring specification `76hik-sih74` Section 4.2 (`RUN-*` finding codes) to 100% bound and reachable enforcement by:

1. Implementing proposed `verify_run_commit_contents` in `agent_workflows/ipd_lifecycle.py` (wired into `agent_workflows/ipd_lifecycle.py::finalize_precheck`) and binding `RUN-COMMIT-CONTENTS` in `agent_workflows/run_evidence.py::RUN_FINDING_CODES`.
2. Retiring the unbuilt `RUN-COMMIT-GATEWAY` row from specification `76hik-sih74` Section 4.2 and `agent_workflows/run_evidence.py::RUN_FINDING_CODES` following the `RUN-NO-PUSH` retirement precedent (`60baj-rag88`), leaving 11 bound and reachable `RUN-*` codes and zero unbuilt promises.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement and bind RUN-COMMIT-CONTENTS

- [ ] E-01 Implement `verify_run_commit_contents` in `agent_workflows/ipd_lifecycle.py` and call it from `finalize_precheck`
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents(repo_root, *, base_head, plan_id6, owned_paths, head_ref="HEAD")` verifies that when `base_head` is a valid commit and `owned_paths` is non-empty and trailered `AW-Item` commits exist in `base_head..HEAD`: (a) at least one commit owned by `plan_id6` exists, (b) `base_head` is an ancestor of `HEAD` (reconciled commit parentage), (c) every `plan_id6`-owned commit contains no unrelated or foreign-owned paths outside `owned_paths` (excluding the plan's own companion metadata log and plan file), and (d) the union of paths across `plan_id6`-owned commits covers the committed `owned_paths`. When no `AW-Item` trailers exist in `base_head..HEAD`, the predicate degrades honestly without breaking legacy untrailered commits (`_commit_run_ownership` fail-closed-on-foreign / legacy-compatible rule). `finalize_precheck` calls `verify_run_commit_contents` and records a `RUN-COMMIT-CONTENTS` refusal when an owned commit mismatches `owned_paths` or has unreconciled parentage.
  - Execution state: pending

- [ ] E-02 Bind `RUN-COMMIT-CONTENTS` and retire `RUN-COMMIT-GATEWAY` in `agent_workflows/run_evidence.py`
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/run_evidence.py::RUN_FINDING_CODES`, `RUN-COMMIT-CONTENTS` changes from `UNBOUND_BY_DEPENDENCY` to `BOUND` with `predicates=("ipd_lifecycle.verify_run_commit_contents", "ipd_lifecycle._trailer_owned_committed_paths")` and `waiting_on=""`. `RUN-COMMIT-GATEWAY` is removed from `RUN_FINDING_CODES` with a recorded retirement comment (beside the `RUN-NO-PUSH` note) documenting why it is retired (no host intercepts agent shell `git commit` argv; `host_sandbox_profile.CAP_COMMIT_GATEWAY` stays declared-never-probed fail-closed; `runner_shared.check_lane_hook_bypass` remains the shipped post-hoc hook re-run detector). `validate_finding_table` updates its expected table count from `12` to `11` and `run_finding_codes` docstring updates to 11 codes.
  - Execution state: pending

### Task group 2: Amend specification 76hik-sih74 Section 4.2 and update/add behavioral tests

- [ ] E-03 Amend specification `76hik-sih74` Section 4.2 to retire `RUN-COMMIT-GATEWAY` and record `RUN-COMMIT-CONTENTS` binding
  - Depends on: E-02
  - Expected outcome: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.2 removes the `RUN-COMMIT-GATEWAY` table row, updates the transcription-note count from `12` to `11`, adds a dated retirement paragraph beside `RUN-NO-PUSH` explaining the withdrawal and citing `runner_shared.check_lane_hook_bypass` and `host_sandbox_profile.CAP_COMMIT_GATEWAY`, updates the Section 2.1 cross-reference to `RUN-COMMIT-GATEWAY`, and leaves all 11 surviving Section 4.2 table cells byte-identical to `agent_workflows/run_evidence.py::RUN_FINDING_CODES`.
  - Execution state: pending

- [ ] E-04 Update Section 4.2 table-pinning tests and add behavioral tests in `tests/test_run_commit_contents.py`
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, and `tests/test_run_finding_reachability.py` assert 11 `RUN-*` rows and confirm all 11 are `BOUND` and `REACHABLE` (`bound_run_finding_codes_reachability().unreachable == ()`). New `tests/test_run_commit_contents.py` exercises `verify_run_commit_contents` and `finalize_precheck` on temporary git repositories covering: (1) matching trailered commit path union passes, (2) trailered commit containing an extra unrelated path fails with `RUN-COMMIT-CONTENTS`, (3) missing owned path from trailered commits fails with `RUN-COMMIT-CONTENTS`, (4) broken parentage (non-ancestor `base_head`) fails with `RUN-COMMIT-CONTENTS`, and (5) legacy untrailered commits do not false-fail.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/run_evidence.py::validate_finding_table` enforces `len(RUN_FINDING_CODES) == 12` (`RC-COUNT`) and checks every `BOUND` row's predicates via `prove_predicate_reachability` (`RC-UNREACHABLE-BINDING`). Changing the table size requires updating `validate_finding_table`, specification `76hik-sih74` Section 4.2, and both byte-equality tests (`tests/test_run_finding_spec_transcription.py` and `tests/test_run_finding_abort_partition.py`) together.
- `agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths` already parses `AW-Item` trailers in `base_head..HEAD` via a single `git log` call (`0x1e` / `0x1f` record delimiters) and returns `TrailerAttribution(owned_paths, owned_count, foreign_count, unknown_count, foreign_paths, unknown_paths)`. `verify_run_commit_contents` builds directly on this helper rather than re-parsing git trailers.
- `agent_workflows/ipd_lifecycle.py::_commit_run_ownership` documents the fail-closed-on-foreign / legacy-compatible rule: untrailered commits classify as `unknown`, never `foreign`, because the historical corpus contains untrailered commits.
- `agent_workflows/host_sandbox_profile.py::CAP_COMMIT_GATEWAY` (`supports_commit_gateway`) is declared-never-probed (`False` on every host) so host capability gating stays fail-closed even after `RUN-COMMIT-GATEWAY` is retired from Section 4.2 (mirroring how Section 5.2 kept push-denial as a host requirement after `60baj-rag88` retired `RUN-NO-PUSH`).
- Tests must assert observable behavior and outcomes only (no `inspect`, `ast`, regex, or source-code-pinning checks).

### Verification and retirement flow

```mermaid
flowchart TD
    Pre["finalize_precheck(repo_root, plan_path)"] --> Trailers["ipd_lifecycle._trailer_owned_committed_paths(base_head..HEAD)"]
    Trailers --> HasOwned{"AW-Item owned commits exist?"}
    HasOwned -->|No| Legacy["Pass untrailered compatibility path"]
    HasOwned -->|Yes| Ancestor{"base_head is ancestor of HEAD?"}
    Ancestor -->|No| Fail["Refuse with RUN-COMMIT-CONTENTS"]
    Ancestor -->|Yes| Union{"Owned commit path union equals action-owned delta?"}
    Union -->|No| Fail
    Union -->|Yes| Pass["Pass RUN-COMMIT-CONTENTS check"]
```

## Findings

- At current `HEAD`, `agent_workflows/run_evidence.py::RUN_FINDING_CODES` holds 12 rows: 10 `BOUND` (all 10 verified `REACHABLE` via `bound_run_finding_codes_reachability()`) and 2 `UNBOUND_BY_DEPENDENCY` (`RUN-COMMIT-CONTENTS` and `RUN-COMMIT-GATEWAY`).
- `RUN-COMMIT-CONTENTS` already has both a trailer writer (`agent_workflows/git_commit_helper.py::run_item_trailers`) and a trailer reader (`agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths`), so only the commit tree-diff contents proof and parentage check remain to build.
- `RUN-COMMIT-GATEWAY` depends on host-level interception of agent `git commit` invocations, which no host implements; `agent_workflows/runner_shared.py::check_lane_hook_bypass` provides post-hoc hook re-run detection without observing argv. Retiring `RUN-COMMIT-GATEWAY` matches the `60baj-rag88` `RUN-NO-PUSH` precedent.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/ipd_lifecycle.py`**:
   - Add a `CommitContentsResult(NamedTuple)` (with `ok: bool`, `detail: str`, `commit_shas: Tuple[str, ...]`, `extra_paths: Tuple[str, ...]`, `missing_paths: Tuple[str, ...]`) and `verify_run_commit_contents(repo_root, *, base_head, plan_id6, owned_paths, head_ref="HEAD") -> CommitContentsResult`.
   - Check `git merge-base --is-ancestor <base_head> <head_ref>` for parentage continuity.
   - Read `TrailerAttribution` via `_trailer_owned_committed_paths(repo_root, base_head, plan_id6)`. When `owned_count == 0`, return `ok=True` if no `AW-Item` trailers exist in the range (preserving legacy untrailered compatibility) or fail when `owned_paths` is non-empty and commits in the range carry foreign `AW-Item` trailers for other items only.
   - When `owned_count > 0`, compare `owned_paths` (excluding the plan's own file and `.aw/records/meta/<plan_id6>.jsonl`, which lifecycle finalize commits separately) against the trailered owned commit path union; report any extra unrelated paths or missing committed paths with the offending commit SHA(s).
   - Call `verify_run_commit_contents` inside `_finalize_precheck_impl` when `base_head` is resolved and record `RUN-COMMIT-CONTENTS` failure details on mismatch.
2. **`agent_workflows/run_evidence.py`**:
   - Update `RUN-COMMIT-CONTENTS` in `RUN_FINDING_CODES` to `binding=BOUND`, `predicates=("ipd_lifecycle.verify_run_commit_contents", "ipd_lifecycle._trailer_owned_committed_paths")`, `waiting_on=""`.
   - Remove `RUN-COMMIT-GATEWAY` from `RUN_FINDING_CODES`, add a retirement comment beside `RUN-NO-PUSH`, and update `validate_finding_table` to require `len(RUN_FINDING_CODES) == 11`.
3. **`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`**:
   - Remove the `RUN-COMMIT-GATEWAY` row from Section 4.2, update the Section 4.2 transcription note count from 12 to 11, add a dated retirement paragraph citing `runner_shared.check_lane_hook_bypass` and `host_sandbox_profile.CAP_COMMIT_GATEWAY`, and update the Section 2.1 cross-reference sentence that calls `RUN-COMMIT-GATEWAY` `UNBOUND-BY-DEPENDENCY`.
4. **`tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, `tests/test_run_commit_contents.py`**:
   - Update Section 4.2 expected row count from 12 to 11 in transcription and abort-partition tests.
   - Verify all 11 `RUN-*` codes are `BOUND` and `REACHABLE` in `tests/test_run_finding_reachability.py`.
   - Add `tests/test_run_commit_contents.py` covering positive match, extra unrelated path, missing owned path, broken parentage, and legacy untrailered compatibility through both `verify_run_commit_contents` and `finalize_precheck`.

## Deferred / out of scope (with reason)

- Expanding `IPD_EXEC_FINDING_CODES` and building the unified finding-code registry for Sections 4.3 through 4.11 plus Section 6.2 resolution: owned by sibling child plan `77zav-vaf49` (Order 03 of Set `findcodes`).
  - Carrier: 77zav-vaf49
- Host-level commit-gateway interception (`host_sandbox_profile.CAP_COMMIT_GATEWAY`): remains declared-never-probed fail-closed because no host intercepts agent shell `git commit` argv.
  - Carrier-Declined: no host supports commit-gateway interception; retiring RUN-COMMIT-GATEWAY matches the 60baj-rag88 RUN-NO-PUSH precedent while keeping host_sandbox_profile fail-closed and runner_shared.check_lane_hook_bypass active.

## Scope check

- Over-scope: none. Touches only `ipd_lifecycle.py`, `run_evidence.py`, specification `76hik-sih74` Section 4.2 (plus its Section 2.1 cross-reference), and the four Section 4.2 test files.
- Under-scope: none. Every invariant tied to `RUN-COMMIT-CONTENTS` and `RUN-COMMIT-GATEWAY` (runtime predicate, table validator, reachability prover, spec transcription, abort partition, and behavioral tests) is covered.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py tests/test_run_finding_reachability.py tests/test_ipd_lifecycle.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.2 (and Section 2.1 cross-reference), declared in `Scope-Paths`.

## Open questions

No open questions. `RUN-COMMIT-CONTENTS` builds directly on shipped `_trailer_owned_committed_paths`, and retiring `RUN-COMMIT-GATEWAY` follows the maintainer-approved `60baj-rag88` `RUN-NO-PUSH` precedent.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_ipd_lifecycle.py` showing 0 failures across all five `verify_run_commit_contents` and `finalize_precheck` scenarios (matching delta, extra unrelated path, missing owned path, broken parentage, legacy untrailered compatibility).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence; print(run_evidence.validate_finding_table()); print(run_evidence.bound_run_finding_codes_reachability())"` confirming `ok=True`, 11 `RUN-*` codes, `RUN-COMMIT-CONTENTS` in `reachable`, `RUN-COMMIT-GATEWAY` absent, and `unreachable=()`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py` showing 0 failures and 11-row byte equality between specification `76hik-sih74` Section 4.2 and `run_evidence.RUN_FINDING_CODES`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py tests/test_run_finding_reachability.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`, all exiting 0 with 0 failures.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `Scope-Paths` covers `agent_workflows/ipd_lifecycle.py`, `agent_workflows/run_evidence.py`, `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, and `tests/test_run_commit_contents.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 29huc-saj30 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Upon completing all `E-*` and `V-*` items, run `aw ipd finalize 29huc-saj30 --actor <agent/model> --message <summary> --apply`.
