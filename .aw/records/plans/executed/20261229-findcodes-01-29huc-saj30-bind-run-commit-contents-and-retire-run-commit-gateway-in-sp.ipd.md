---
id: 29huc-saj30
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/29huc-saj30.jsonl; use `aw show 29huc-saj30`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Bind RUN-COMMIT-CONTENTS and retire RUN-COMMIT-GATEWAY in spec 76hik-sih74 4.2

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Bring specification `76hik-sih74` Section 4.2 (`RUN-*` finding codes) to 100% bound and reachable enforcement (following the maintainer's 2026-12-29 resolution of `OQ-01` to retire `RUN-COMMIT-GATEWAY`) by:

1. Implementing proposed `verify_run_commit_contents` in `agent_workflows/ipd_lifecycle.py` (wired into `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl`) and binding `RUN-COMMIT-CONTENTS` in `agent_workflows/run_evidence.py::RUN_FINDING_CODES`.
2. Per maintainer resolution of `OQ-01` (2026-12-29), retiring the unbuilt `RUN-COMMIT-GATEWAY` row from specification `76hik-sih74` Section 4.2 and `agent_workflows/run_evidence.py::RUN_FINDING_CODES` following the `RUN-NO-PUSH` retirement precedent (`60baj-rag88`), leaving 11 bound and reachable `RUN-*` codes and zero unbuilt promises.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement and bind RUN-COMMIT-CONTENTS

- [x] E-01 Implement `verify_run_commit_contents` in `agent_workflows/ipd_lifecycle.py` and call it from `_finalize_precheck_impl`
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths` is extended backward-compatibly with optional `head_ref: str = "HEAD"` and optional `owned_commit_shas` / per-commit path fields on `TrailerAttribution` (defaulting empty so existing callers keep working). `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents(repo_root, *, base_head, plan_id6, owned_paths, head_ref="HEAD", plan_rel=None)` verifies: (a) `base_head` is an ancestor of `head_ref` via `git merge-base --is-ancestor` (reconciled commit parentage, enforced unconditionally regardless of trailers); (b) when `owned_count == 0`, fails closed when `owned_paths` is non-empty and `foreign_count > 0` with `unknown_count == 0` (all commits in range are trailered and belong only to other items), while degrading honestly (`ok=True`) when `unknown_count > 0` or zero trailered commits exist (preserving legacy untrailered compatibility and `tests/test_finalize_trailer_attribution.py::FinalizeTrailerAttributionTests.test_case_3_foreign_falls_back`); (c) when `owned_count > 0`, every non-implicit path across `plan_id6`-owned commits (excluding paths matched by `_is_implicitly_allowed(p, plan_rel, plan_id=plan_id6)`) belongs to `owned_paths` (reporting any extra unrelated paths with offending commit SHAs) and the union of `plan_id6`-owned commits covers every non-implicit path in `owned_paths` (reporting any missing paths). `_finalize_precheck_impl` computes `committed_owned` from `sources.committed` (excluding `_is_implicitly_allowed`, `layout_renamed`, `disregarded_unowned`, and legacy `trailered.unknown_paths` when `trailered.unknown > 0` so mixed trailered/untrailered history in `test_case_1_own_trailer_demands` does not false-fail), calls `verify_run_commit_contents`, records `evidence["commit_contents"]`, and returns `EXIT_FINDINGS` with a `[RUN-COMMIT-CONTENTS]` finding when verification fails.
  - Execution state: performed

- [x] E-02 Bind `RUN-COMMIT-CONTENTS` and retire `RUN-COMMIT-GATEWAY` in `agent_workflows/run_evidence.py`
  - Depends on: E-01
  - Expected outcome: In `agent_workflows/run_evidence.py::RUN_FINDING_CODES`, `RUN-COMMIT-CONTENTS` changes from `UNBOUND_BY_DEPENDENCY` to `BOUND` with `predicates=("ipd_lifecycle.verify_run_commit_contents", "ipd_lifecycle._trailer_owned_committed_paths")` and `waiting_on=""`. Per maintainer resolution of `OQ-01` (2026-12-29), `RUN-COMMIT-GATEWAY` is removed from `RUN_FINDING_CODES` with a recorded retirement comment (beside the `RUN-NO-PUSH` note) documenting the 2026-12-29 maintainer ruling (`29huc-saj30` `OQ-01`) and why it is retired (no host intercepts agent shell `git commit` argv; `host_sandbox_profile.CAP_COMMIT_GATEWAY` stays declared-never-probed fail-closed; `runner_shared.check_lane_hook_bypass` remains the shipped post-hoc hook re-run detector), `validate_finding_table` updates its expected table count from `12` to `11`, and `run_finding_codes` docstring updates to 11 codes.
  - Execution state: performed

### Task group 2: Amend specification 76hik-sih74 Section 4.2 and update/add behavioral tests

- [x] E-03 Amend specification `76hik-sih74` Section 4.2 (plus preamble and Section 2.1 cross-references) to record `RUN-COMMIT-CONTENTS` binding and retire `RUN-COMMIT-GATEWAY`
  - Depends on: E-02
  - Expected outcome: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` updates Section 4.2 to remove the `RUN-COMMIT-GATEWAY` table row (per maintainer resolution of `OQ-01` on 2026-12-29), updates the transcription-note count from `12` to `11`, updates the `RUN-NO-PUSH` prose ("TWELVE codes") and the 2026-09-05 `RUN-COMMIT-GATEWAY` qualification note so Section 4.2 does not contradict itself, adds a dated retirement paragraph beside `RUN-NO-PUSH` citing the 2026-12-29 maintainer ruling (`29huc-saj30` `OQ-01`), `runner_shared.check_lane_hook_bypass`, and `host_sandbox_profile.CAP_COMMIT_GATEWAY`, updates the Preamble (lines 70-76) and Section 2.1 cross-reference to `RUN-COMMIT-GATEWAY`, and leaves all 11 surviving Section 4.2 table cells byte-identical to `agent_workflows/run_evidence.py::RUN_FINDING_CODES`.
  - Execution state: performed

- [x] E-04 Update all Section 4.2 table-pinning and capability-consistency tests (`tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, `tests/test_run_evidence_completion.py`, `tests/test_host_capability_extension.py`) and add behavioral tests in `tests/test_run_commit_contents.py`
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, `tests/test_run_evidence_completion.py` (updating row count 12 -> 11, updating the 11-code bound partition and 0-code unbound assertion so `test_unbound_codes_claim_no_predicate_and_name_what_they_wait_on` checks every unbound code without failing on an empty unbound set), and `tests/test_host_capability_extension.py` (updating `CommitGatewayClaimConsistencyTests.test_commit_gateway_claim_consistency` Leg 2 to assert `RUN-COMMIT-GATEWAY` is absent from `RUN_FINDING_CODES` while keeping Legs 1 and 3 fail-closed) all pass and confirm all 11 `RUN-*` codes are `BOUND` and `REACHABLE` (`bound_run_finding_codes_reachability().unreachable == ()`). New `tests/test_run_commit_contents.py` exercises `verify_run_commit_contents` and `finalize_precheck` on temporary git repositories covering: (1) matching trailered commit path union passes, (2) trailered commit containing an extra unrelated path fails with `RUN-COMMIT-CONTENTS` naming the offending commit SHA, (3) missing owned path from trailered commits fails with `RUN-COMMIT-CONTENTS`, (4) broken parentage (non-ancestor `base_head`) fails with `RUN-COMMIT-CONTENTS`, (5) foreign-only trailered commits with zero unknown commits and non-empty `owned_paths` fail closed, and (6) legacy untrailered commits and mixed trailered/untrailered commits (`test_finalize_trailer_attribution.py`) do not false-fail.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/run_evidence.py::validate_finding_table` enforces `len(RUN_FINDING_CODES) == 12` (`RC-COUNT`) and checks every `BOUND` row's predicates via `prove_predicate_reachability` (`RC-UNREACHABLE-BINDING`). Changing the table size and binding partition requires updating `validate_finding_table`, specification `76hik-sih74` Section 4.2, and all four Section 4.2 / capability-consistency test modules (`tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_evidence_completion.py`, and `tests/test_host_capability_extension.py`) together.
- `agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths` parses `AW-Item` trailers in `base_head..HEAD` via a single `git log` call (`0x1e` / `0x1f` record delimiters) and returns `TrailerAttribution(paths, owned, foreign, unknown, foreign_paths, unknown_paths)`. Extending it with optional `head_ref: str = "HEAD"` and optional `owned_commit_shas` / per-commit path tuples lets `verify_run_commit_contents` reuse it cleanly while preserving backward compatibility.
- `agent_workflows/ipd_lifecycle.py::_commit_run_ownership` documents the fail-closed-on-foreign / legacy-compatible rule: untrailered commits classify as `unknown`, never `foreign`, because the historical corpus contains untrailered commits. `tests/test_finalize_trailer_attribution.py::FinalizeTrailerAttributionTests` (`test_case_1_own_trailer_demands`, `test_case_3_foreign_falls_back`) pins mixed untrailered + trailered commit behavior at finalize.
- `agent_workflows/host_sandbox_profile.py::CAP_COMMIT_GATEWAY` (`supports_commit_gateway`) is declared-never-probed (`False` on every host) so host capability gating stays fail-closed after `RUN-COMMIT-GATEWAY` is retired from Section 4.2 (mirroring how Section 5.2 kept push-denial as a host requirement after `60baj-rag88` retired `RUN-NO-PUSH`).
- Tests must assert observable behavior and outcomes only (no `inspect`, `ast`, regex, or source-code-pinning checks).

### Verification and retirement flow

```mermaid
flowchart TD
    Pre["_finalize_precheck_impl(repo_root, plan_path)"] --> Ancestor{"base_head is ancestor of head_ref?"}
    Ancestor -->|No| Fail["Refuse with RUN-COMMIT-CONTENTS"]
    Ancestor -->|Yes| Trailers["ipd_lifecycle._trailer_owned_committed_paths(base_head..head_ref)"]
    Trailers --> HasOwned{"owned > 0?"}
    HasOwned -->|No| ForeignOnly{"foreign > 0 and unknown == 0 and owned_paths non-empty?"}
    ForeignOnly -->|Yes| Fail
    ForeignOnly -->|No| Legacy["Pass untrailered compatibility path"]
    HasOwned -->|Yes| Union{"Non-implicit owned commit union equals committed_owned?"}
    Union -->|No| Fail
    Union -->|Yes| Pass["Pass RUN-COMMIT-CONTENTS check"]
```

## Findings

- At current `HEAD`, `agent_workflows/run_evidence.py::RUN_FINDING_CODES` holds 12 rows: 10 `BOUND` (all 10 verified `REACHABLE` via `bound_run_finding_codes_reachability()`) and 2 `UNBOUND_BY_DEPENDENCY` (`RUN-COMMIT-CONTENTS` and `RUN-COMMIT-GATEWAY`).
- `RUN-COMMIT-CONTENTS` already has both a trailer writer (`agent_workflows/git_commit_helper.py::run_item_trailers`) and a trailer reader (`agent_workflows/ipd_lifecycle.py::_trailer_owned_committed_paths`), so extending `_trailer_owned_committed_paths` for `head_ref` and commit SHAs plus building `verify_run_commit_contents` completes the commit contents proof and parentage check.
- `RUN-COMMIT-GATEWAY` depends on host-level interception of agent `git commit` invocations, which no host implements; `agent_workflows/runner_shared.py::check_lane_hook_bypass` provides post-hoc hook re-run detection without observing argv. On 2026-12-29, the maintainer resolved `OQ-01` to retire `RUN-COMMIT-GATEWAY` from approved specification `76hik-sih74` Section 4.2 and `agent_workflows/run_evidence.py::RUN_FINDING_CODES`, following the `RUN-NO-PUSH` retirement precedent (`60baj-rag88`) while keeping `CAP_COMMIT_GATEWAY` declared-never-probed fail-closed and `runner_shared.check_lane_hook_bypass` active.
- Both `tests/test_run_evidence_completion.py` (which asserts 12 rows, non-empty `unbound_run_finding_codes()`, and the 10/2 partition) and `tests/test_host_capability_extension.py` (`CommitGatewayClaimConsistencyTests` Leg 2 asserting `RUN-COMMIT-GATEWAY` is present as `UNBOUND_BY_DEPENDENCY`) directly test `RUN_FINDING_CODES` and must be updated alongside `tests/test_run_finding_spec_transcription.py` and `tests/test_run_finding_abort_partition.py`.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/ipd_lifecycle.py`**:
   - Extend `TrailerAttribution` with backward-compatible optional fields `owned_commit_shas: Tuple[str, ...] = ()` and `owned_commits: Tuple[Tuple[str, FrozenSet[str]], ...] = ()`, and add optional `head_ref: str = "HEAD"` to `_trailer_owned_committed_paths(repo_root, base_head, plan_id6, *, head_ref="HEAD")`.
   - Add `CommitContentsResult(NamedTuple)` (with `ok: bool`, `detail: str`, `commit_shas: Tuple[str, ...]`, `extra_paths: Tuple[str, ...]`, `missing_paths: Tuple[str, ...]`) and `verify_run_commit_contents(repo_root, *, base_head, plan_id6, owned_paths, head_ref="HEAD", plan_rel=None) -> CommitContentsResult`.
   - Check `git merge-base --is-ancestor <base_head> <head_ref>` first for parentage continuity; fail closed with `ok=False` when `base_head` is not an ancestor of `head_ref`.
   - Read `TrailerAttribution` via `_trailer_owned_committed_paths(repo_root, base_head, plan_id6, head_ref=head_ref)`. Filter both `owned_paths` and trailered owned commit paths by excluding implicitly allowed lifecycle files via `_is_implicitly_allowed(p, plan_rel or "", plan_id=plan_id6)`.
   - When `owned == 0`: if `owned_paths` is non-empty and `foreign > 0` and `unknown == 0`, fail closed with `missing_paths = tuple(sorted(expected_owned))`; otherwise return `ok=True` (honest untrailered legacy compatibility).
   - When `owned > 0`: compare `expected_owned` against the filtered trailered owned commit path union; report any `extra_paths` (with the offending commit SHA(s) from `owned_commits`) or `missing_paths`, returning `ok=False` on any mismatch.
   - Call `verify_run_commit_contents` inside `_finalize_precheck_impl` when `base_head` is resolved, passing `committed_owned = {p for p in sources.committed if not _is_implicitly_allowed(p, plan_rel, plan_id=plan_id) and p not in layout_renamed and p not in disregarded_unowned} - (set(trailered.unknown_paths) if trailered.unknown > 0 else set())` and `plan_rel=plan_rel`; record `evidence["commit_contents"]` and return `(EXIT_FINDINGS, ..., evidence, (f"[RUN-COMMIT-CONTENTS] ...",))` on failure.
2. **`agent_workflows/run_evidence.py`**:
   - Update `RUN-COMMIT-CONTENTS` in `RUN_FINDING_CODES` to `binding=BOUND`, `predicates=("ipd_lifecycle.verify_run_commit_contents", "ipd_lifecycle._trailer_owned_committed_paths")`, `waiting_on=""`.
   - Per maintainer resolution of `OQ-01` (2026-12-29): remove `RUN-COMMIT-GATEWAY` from `RUN_FINDING_CODES`, add a retirement comment beside `RUN-NO-PUSH` citing the 2026-12-29 maintainer ruling (`29huc-saj30` `OQ-01`), and update `validate_finding_table` to require `len(RUN_FINDING_CODES) == 11` and `run_finding_codes` docstring to 11 codes.
3. **`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`**:
   - Per maintainer resolution of `OQ-01` (2026-12-29): remove the `RUN-COMMIT-GATEWAY` row from Section 4.2, update the Section 4.2 transcription note count (`12` -> `11`), update the `RUN-NO-PUSH` "TWELVE codes" text and the 2026-09-05 `RUN-COMMIT-GATEWAY` qualification note, add a dated retirement paragraph citing the 2026-12-29 maintainer ruling (`29huc-saj30` `OQ-01`), `runner_shared.check_lane_hook_bypass`, and `host_sandbox_profile.CAP_COMMIT_GATEWAY`, and update the Preamble (lines 70-76) and Section 2.1 cross-reference sentence.
4. **`tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, `tests/test_run_evidence_completion.py`, `tests/test_host_capability_extension.py`, `tests/test_run_commit_contents.py`**:
   - Update Section 4.2 expected row count (`12` -> `11`) and binding partition assertions across transcription, abort-partition, and completion tests (allowing 0 unbound rows cleanly in `test_unbound_codes_claim_no_predicate_and_name_what_they_wait_on`).
   - Update `CommitGatewayClaimConsistencyTests` Leg 2 in `tests/test_host_capability_extension.py` to assert `RUN-COMMIT-GATEWAY` is absent from `RUN_FINDING_CODES` while Legs 1 and 3 remain fail-closed.
   - Verify all 11 `RUN-*` codes are `BOUND` and `REACHABLE` in `tests/test_run_finding_reachability.py`.
   - Add `tests/test_run_commit_contents.py` covering positive match, extra unrelated path with commit SHA reporting, missing owned path, broken parentage, foreign-only trailered failure, and legacy untrailered / mixed-commit compatibility through both `verify_run_commit_contents` and `finalize_precheck`.

## Deferred / out of scope (with reason)

- Expanding `IPD_EXEC_FINDING_CODES` and building the unified finding-code registry for Sections 4.3 through 4.11 plus Section 6.2 resolution: owned by sibling child plan `77zav-vaf49` (Order 03 of Set `findcodes`).
  - Carrier: 77zav-vaf49
- Host-level commit-gateway interception (`host_sandbox_profile.CAP_COMMIT_GATEWAY`): remains declared-never-probed fail-closed because no host intercepts agent shell `git commit` argv.
  - Carrier-Declined: no host supports commit-gateway interception; host_sandbox_profile remains declared-never-probed fail-closed and runner_shared.check_lane_hook_bypass remains active (Section 4.2 RUN-COMMIT-GATEWAY retirement authorized by maintainer resolution of OQ-01 on 2026-12-29).

## Scope check

- Over-scope: none. Touches only `ipd_lifecycle.py`, `run_evidence.py`, specification `76hik-sih74` (Section 4.2 plus preamble and Section 2.1 cross-references), and the six directly coupled Section 4.2 / capability / commit-contents test modules (9 total `scope_paths`).
- Under-scope: none. Every invariant tied to `RUN-COMMIT-CONTENTS` and `RUN-COMMIT-GATEWAY` (runtime predicate, table validator, reachability prover, spec transcription, abort partition, completion partition, capability consistency, and behavioral tests) is covered.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_finalize_trailer_attribution.py tests/test_ipd_lifecycle_cli.py tests/test_ipd_lifecycle_restored_behavior.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py tests/test_run_finding_reachability.py tests/test_run_evidence_completion.py tests/test_host_capability_extension.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 4.2 (plus preamble lines 70-76 and Section 2.1 cross-reference), declared in `Scope-Paths`.

## Open questions

### OQ-01: Should `RUN-COMMIT-GATEWAY` be retired from approved specification `76hik-sih74` Section 4.2 or kept as `UNBOUND-BY-DEPENDENCY`?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-001
- Carrier: 57yam-tuq41
- Question: Approved specification `76hik-sih74` Section 4.2 defines `RUN-COMMIT-GATEWAY` as a finding code requiring host-level interception of agent `git commit` command arguments, and `tests/test_host_capability_extension.py::CommitGatewayClaimConsistencyTests` currently asserts that `RUN-COMMIT-GATEWAY` remains in `agent_workflows/run_evidence.py::RUN_FINDING_CODES` as `UNBOUND_BY_DEPENDENCY`. No host intercepts agent shell `git commit` argv, `agent_workflows/host_sandbox_profile.py::CAP_COMMIT_GATEWAY` stays declared-never-probed fail-closed, and `agent_workflows/runner_shared.py::check_lane_hook_bypass` provides post-hoc hook re-run detection. Unlike `RUN-NO-PUSH` (retired by executed plan `60baj-rag88` after an explicit 2026-09-08 maintainer ruling), no recorded maintainer ruling authorizes removing `RUN-COMMIT-GATEWAY` from `76hik-sih74`. Should plan `29huc-saj30` (Option 1) retire `RUN-COMMIT-GATEWAY` from specification `76hik-sih74` Section 4.2 and `RUN_FINDING_CODES` (leaving 11 of 11 `RUN-*` codes bound and reachable while keeping `CAP_COMMIT_GATEWAY` fail-closed and `check_lane_hook_bypass` active), or (Option 2) keep `RUN-COMMIT-GATEWAY` in Section 4.2 and `RUN_FINDING_CODES` as `UNBOUND_BY_DEPENDENCY` (12 rows: 11 bound, 1 unbound) and scope `29huc-saj30` strictly to binding `RUN-COMMIT-CONTENTS`?
- Recommendation: Option 1 (retire `RUN-COMMIT-GATEWAY` from Section 4.2 and `RUN_FINDING_CODES` while keeping `CAP_COMMIT_GATEWAY` declared-never-probed fail-closed and `check_lane_hook_bypass` active) - strength: strong.
- Resolution or deferral rationale: pending maintainer decision on retiring `RUN-COMMIT-GATEWAY` from approved specification `76hik-sih74` Section 4.2. RESOLVED 2026-12-29 by the user via /askme: Retire RUN-COMMIT-GATEWAY from specification 76hik-sih74 Section 4.2 and RUN_FINDING_CODES (Option 1). No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_finalize_trailer_attribution.py tests/test_ipd_lifecycle_cli.py tests/test_ipd_lifecycle_restored_behavior.py` showing 0 failures across all six `verify_run_commit_contents` and `finalize_precheck` scenarios (matching delta, extra unrelated path with offending SHA, missing owned path, broken parentage, foreign-only trailered failure, legacy untrailered and mixed-commit compatibility).
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_finalize_trailer_attribution.py tests/test_ipd_lifecycle_cli.py tests/test_ipd_lifecycle_restored_behavior.py` (exit 0): `collected 93 items` -> `tests/test_ipd_lifecycle_cli.py (73 passed)`, `tests/test_run_commit_contents.py (6 passed)`, `tests/test_ipd_lifecycle_restored_behavior.py (8 passed)`, `tests/test_finalize_trailer_attribution.py (6 passed)` -> `93 passed in 30.14s`, `0 unlisted slow tests`. Also ran combined 9-file required validation suite (exit 0): `243 passed in 38.85s`, `0 unlisted slow tests`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence; print(run_evidence.validate_finding_table()); print(run_evidence.bound_run_finding_codes_reachability())"` confirming `ok=True`, 11 `RUN-*` codes, `RUN-COMMIT-CONTENTS` in `reachable`, `RUN-COMMIT-GATEWAY` absent, and `unreachable=()`.
  - Observed evidence: Ran `python3 -c "from agent_workflows import run_evidence; print(run_evidence.validate_finding_table()); print(run_evidence.bound_run_finding_codes_reachability())"` (exit 0): `EvidenceValidationResult(ok=True, findings=())` and `BoundReachabilityPartition(reachable=('RUN-FROZEN-IDENTITY', 'RUN-STRUCTURE-PREFLIGHT', 'RUN-BASELINE-OWNERSHIP', 'RUN-LEDGER-INTEGRITY', 'RUN-HOST-CAPABILITY', 'RUN-HOST-ATTEMPT', 'RUN-FRESH-VERIFIER', 'RUN-SCOPE-DELTA', 'RUN-COMMIT-CONTENTS', 'RUN-CHECK-FRESHNESS', 'RUN-CROSS-TREE'), unreachable=())`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py` showing 0 failures and byte equality between specification `76hik-sih74` Section 4.2 and `run_evidence.RUN_FINDING_CODES`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py` (exit 0): `collected 12 items` -> `tests/test_run_finding_abort_partition.py (9 passed)`, `tests/test_run_finding_spec_transcription.py (3 passed)` -> `12 passed in 8.64s`, `0 unlisted slow tests`. Also ran `aw specs check 76hik-sih74` (exit 0): `aw specs check: all specs conform. 1 specs checked.`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_run_commit_contents.py tests/test_finalize_trailer_attribution.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_abort_partition.py tests/test_run_finding_reachability.py tests/test_run_evidence_completion.py tests/test_host_capability_extension.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`, all exiting 0 with 0 failures.
  - Observed evidence: (1) Targeted 7-file pytest exited 0: `collected 162 items` -> `162 passed in 15.97s`, `0 unlisted slow tests`. (2) Bare `python3 -m pytest` exited 0: `3893 passed, 1 skipped, 7 warnings in 27.09s`, `0 unlisted slow tests` (within 30.00s core budget). (3) `python3 -m mypy agent_workflows` exited 0: `Success: no issues found in 268 source files`. (4) `aw check --agent` exited 0: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49}}`. Also ran `aw check citations --agent` (exit 0, `outcome: conforms`, 0 errors/warnings) and `aw sanitize --agent .` (exit 0, `outcome: clean`, `checked: 12919`, `findings: 0`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The 9 declared `scope_paths` (1 above the 8-file `IPD-Z603` guidance) represent one atomic Section 4.2 change across 2 production modules, 1 specification, and the 6 test files that pin Section 4.2's row count, transcription, binding partition, and commit-gateway claim consistency; splitting those test updates into a separate child would leave the suite red mid-Set.

Human review and explicit approval (`aw ipd set approved 29huc-saj30 --by-human --message ...`) are required before execution.

1. **Open questions**: All open questions are resolved (`OQ-01` was resolved by the maintainer on 2026-12-29 to retire `RUN-COMMIT-GATEWAY` from specification `76hik-sih74` Section 4.2 and `RUN_FINDING_CODES`).
2. **Scope fence**: Declared `Scope-Paths` covers `agent_workflows/ipd_lifecycle.py`, `agent_workflows/run_evidence.py`, `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, `tests/test_run_evidence_completion.py`, `tests/test_host_capability_extension.py`, and `tests/test_run_commit_contents.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 29huc-saj30 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 29huc-saj30 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
