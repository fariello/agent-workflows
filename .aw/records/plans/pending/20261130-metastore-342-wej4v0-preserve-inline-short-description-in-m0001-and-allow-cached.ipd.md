# IPD: Preserve inline Short-Description in m0001 and allow cached-only journal reuse

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal `5qyba0` (`run-20261130T043438Z-3007337`) uncovered two `m0001` description-handling defects tracked in backlog `xlensb`: (1) `agent_workflows/migrations/m0001_convert.py::build_record_log` unconditionally overwrites existing inline `Short-Description` (and research YAML `short-description`) fields from `descriptions.jsonl` on 278 records, causing `m0001_verify.py::verify_round_trip` step-6 verification to refuse `--apply` with 268+ `Field 'short_description' mismatch` errors, while `m0001_describe.py::describe_all` fails to skip records that already have inline descriptions; and (2) `--no-describe` exits before reading `descriptions.jsonl` (`reused=0`), while `--describe-limit` rejects `0`, leaving no way to reuse cached journal entries without invoking a model.
- Scope: Amend spec `4sd62s` Section 4.2 and Section 5.2 step 4, add a shared `extract_inline_short_description` helper in `m0001_convert.py`, preserve inline `Short-Description` / `short-description` in `m0001_convert.build_record_log`, skip inline-described targets in `m0001_describe.describe_all` / `m0001_metadata_v2._plan_and_apply_stage2_locked`, allow `--describe-limit 0` for cached-only journal reuse (zero policy probes, zero model calls) in `m0001_describe.Describer` and `cli.py`, and add behavioral regression tests.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-342-wej4v0-preserve-inline-short-description-in-m0001-and-allow-cached.ipd.md, .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md, agent_workflows/migrations/m0001_convert.py, agent_workflows/migrations/m0001_describe.py, agent_workflows/migrations/m0001_metadata_v2.py, agent_workflows/cli.py, tests/test_m0001_conversion.py, tests/test_m0001_describe.py, tests/test_m0001_roundtrip.py
- Item-Dependencies: executed:0p4b6x
- Status: to-review
- Review-Depth: standard
- Short-Description: Preserve existing inline Short-Description in m0001_convert and m0001_describe, and allow --describe-limit 0 for cached-only reuse
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: xlensb
- Blocks-Release: next
- Set: metastore
- Order: 342
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: wej4v0

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Ensure `m0001` preserves existing valid inline `Short-Description` / `short-description` values verbatim during conversion and description planning (preventing step-6 round-trip mismatches) and supports `--describe-limit 0` for pure cached-only `descriptions.jsonl` reuse with zero model calls or policy probes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: spec sync

- [ ] E-01 Amend `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` in Section 4.2 (`SHORT DESCRIPTION`) and Section 5.2 step 4 to state that records already carrying a valid inline `Short-Description` or YAML `short-description` preserve that authored value verbatim (satisfying AC-10 round-trip fidelity) and are skipped by model description generation, and that `--describe-limit 0` reuses cached journal entries only without calling a model.
  - Depends on: none
  - Expected outcome: Spec `4sd62s` Section 4.2 and Section 5.2 step 4 align with AC-10 round-trip fidelity for inline descriptions and document `--describe-limit 0`.
  - Execution state: pending

### Task group 2: preserve inline `Short-Description` and support `--describe-limit 0`

- [ ] E-02 In `agent_workflows/migrations/m0001_convert.py`, add a shared helper `extract_inline_short_description(text: str, art_type: str) -> Optional[str]` covering bullet blocks (`Short-Description`), prompt comments (`Short-Description`), and research YAML (`short-description` / `Short-Description`). In `m0001_convert.build_record_log`, check `existing_sd = fields.get("short_description")` before calling `_resolve_describer_result`; when `existing_sd` is a non-empty string, keep it verbatim and do not overwrite it or set `description_source="generated"`, `description_model`, or `description_prompt_version`.
  - Depends on: E-01
  - Expected outcome: `build_record_log` preserves existing inline `Short-Description` / `short-description` across all three legacy formats, and `m0001_verify.verify_round_trip` produces zero `short_description` mismatches on inline-described records.
  - Execution state: pending

- [ ] E-03 Update `m0001_describe.py`, `m0001_metadata_v2.py`, and `cli.py` for inline-description skipping and `--describe-limit 0` cached-only reuse: (1) add `has_inline_description: bool = False` on `DescribeTarget`, populate it via `extract_inline_short_description` in `_plan_and_apply_stage2_locked`, and skip inline-described targets in `describe_all` (including in the `--no-describe` branch, with no model call and no `lacking_description` entry); (2) allow `limit == 0` in `Describer.__init__` (rejecting only negative values) and bind `--describe-limit` in `cli.py` to a new `_non_negative_int` validator (leaving shared `_positive_int` unchanged) with updated help text while preserving `--no-describe` semantics.
  - Depends on: E-02
  - Expected outcome: Inline-described records are skipped by description generation, `--describe-limit 0` reuses `descriptions.jsonl` with zero model calls and zero policy probes, and `--no-describe` preserves its existing contract.
  - Execution state: pending

### Task group 3: behavioral tests and validation

- [ ] E-04 Add behavioral tests in `tests/test_m0001_conversion.py`, `tests/test_m0001_describe.py`, and `tests/test_m0001_roundtrip.py` covering: (1) bullet-block, prompt-comment, and research-YAML records carrying inline `Short-Description` / `short-description` preserve that value verbatim even when `descriptions.jsonl` holds a different entry, omit generated-description provenance fields, and pass `m0001_verify.verify_round_trip`; (2) `describe_all` skips inline-described targets without invoking a model or reporting them in `lacking_description`; and (3) `aw migrate metadata --describe-limit 0` reuses matching cached entries from `descriptions.jsonl` with zero model calls and zero policy probes, while reporting only truly undescribed records in `lacking_description`.
  - Depends on: E-03
  - Expected outcome: All new and existing conversion, describer, and round-trip tests pass.
  - Execution state: pending

- [ ] E-05 Run `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and then the bare core test suite (`python3 -m pytest`). Verify both cutover patches still apply cleanly against `HEAD`.
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guards, and the bare core test suite exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Live corpus inspection shows 278 tracked records carry an inline `Short-Description` / `short-description` (206 backlog, 69 IPDs, 2 specs, 1 research report `6wh98r`), and all 278 pass `m0001_describe.validate()`.
- In `m0001_describe.describe_all`, the journal cache lookup `existing_journal.get(target.key)` already runs before `elif eff.limit is not None and uncached_attempted >= eff.limit:`, and the lazy policy probe (`_verify_policy_for_run`) runs only in the `else:` branch. Allowing `limit == 0` therefore gives pure cached-only reuse with zero policy probes and zero model calls.
- `tests/test_m0001_describe.py::test_e08_cli_help_options_agy_refusal_header_model_limit_and_no_describe` explicitly asserts that `--no-describe` skips journal reuse (`Still lacking a description (3):`). Keeping `--no-describe` unchanged and exposing cached-only reuse via `--describe-limit 0` preserves that contract cleanly.
- `agent_workflows/cli.py::_positive_int` is shared with other flags; `--describe-limit` must use a dedicated `_non_negative_int` validator rather than relaxing `_positive_int`.
- Neither `m0001_describe.py` nor `tests/test_m0001_*.py` is modified by either cutover patch; the edits in `m0001_convert.py`, `m0001_metadata_v2.py`, and `cli.py` do not overlap any hunk context in `metastore-code.cutover.patch` or `metastore-docs.cutover.patch`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/migrations/m0001_convert.py::build_record_log` vs `m0001_verify.py::verify_round_trip` | `build_record_log` overwrites `fields["short_description"]` from `descriptions.jsonl` even when the source record already carried an inline `Short-Description` / `short-description`, causing `verify_round_trip` to fail with 268+ `short_description` mismatches. |
| F-02 | `agent_workflows/migrations/m0001_describe.py::Describer.__init__` and `agent_workflows/cli.py` (`--describe-limit`) | `--no-describe` returns before reading `descriptions.jsonl` (`reused=0`), while `--describe-limit` rejects `0`, preventing cached-only journal reuse. |
| F-03 | Live `.aw/state/durable/migrations/m0001/descriptions.jsonl` audit (3,602 cached entries) | After preserving the 278 inline `Short-Description` values, 52 records on `HEAD` (+2 implemented specs modified by `metastore-docs.cutover.patch` = 54 total) still lack both inline `Short-Description` and a digest-matching journal entry; topping up the gitignored main-checkout `descriptions.jsonl` for those ~54 records happens operationally before `5qyba0`/`cxxmyv` `--apply`. |

## Proposed changes (ordered, validatable)

1. E-01: Amend spec `4sd62s` Section 4.2 and Section 5.2 step 4 for inline `Short-Description` preservation and `--describe-limit 0`.
2. E-02: Add `extract_inline_short_description` and preserve inline `Short-Description` in `m0001_convert.build_record_log`.
3. E-03: Skip inline-described targets in `m0001_describe` / `m0001_metadata_v2` and allow `--describe-limit 0` in `m0001_describe.Describer` and `cli.py`.
4. E-04: Add behavioral tests across `tests/test_m0001_conversion.py`, `tests/test_m0001_describe.py`, and `tests/test_m0001_roundtrip.py`.
5. E-05: Run targeted suites, both cutover patch guards, and the bare core test suite.

```mermaid
flowchart TD
    A["Discovered record in m0001"] --> B{"Has non-empty inline Short-Description?"}
    B -->|Yes| C["Skip in describe_all; preserve verbatim in build_record_log"]
    B -->|No| D{"Digest match in descriptions.jsonl?"}
    D -->|Yes| E["Reuse cached description (no model call)"]
    D -->|No| F{"--describe-limit == 0 or limit reached?"}
    F -->|Yes| G["Skip model call & policy probe; report in lacking_description"]
    F -->|No| H["Verify policy and generate description"]
```

## Deferred / out of scope (with reason)

- Topping up the gitignored main-checkout `.aw/state/durable/migrations/m0001/descriptions.jsonl` for the ~54 post-`tub3ir` records lacking both inline `Short-Description` and a digest-matching cache entry (gitignored durable state lives only in the maintainer's main checkout and cannot be committed by an isolated lane).
  - Carrier: 5qyba0
- Allowing explicitly named `.aw/records/` paths in `m0001` preflight and `--include-paths`.
  - Carrier: 0p4b6x
- Clearing the 21 post-migration `aw check meta` findings.
  - Carrier: n8c11t

## Scope check

- Over-scope: none. Only inline `Short-Description` preservation, `--describe-limit 0` cached-only reuse, spec sync, and tests are touched.
- Under-scope: none. Covers bullet-block, prompt-comment, and research-YAML inline descriptions plus cached-only journal reuse while keeping `--no-describe` semantics intact.

## Required tests / validation

- `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` Section 4.2 and Section 5.2 step 4 (E-01) and `agent_workflows/cli.py` `--describe-limit` help text (E-03).

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` showing the Section 4.2 and Section 5.2 step 4 updates for inline `Short-Description` preservation and `--describe-limit 0`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_convert.py` showing `extract_inline_short_description` and the inline-preservation guard in `build_record_log`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_describe.py agent_workflows/migrations/m0001_metadata_v2.py agent_workflows/cli.py` showing `has_inline_description` skipping in `describe_all`, `limit == 0` acceptance in `Describer.__init__`, and `_non_negative_int` on `--describe-limit`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_m0001_conversion.py tests/test_m0001_describe.py tests/test_m0001_roundtrip.py -v` output showing all new inline-preservation, round-trip, `--describe-limit 0`, and existing `--no-describe` tests passing.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the actual pytest summary output for `tests/test_metastore_cutover_patch.py`, `tests/test_metastore_cutover_code_patch.py`, and the bare core gate `python3 -m pytest` (all 0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:0p4b6x`. Commit all changes path-scoped through `aw commit wej4v0 -- <paths>`, verify `aw ipd lint --phase pre-transition`, and finalize via `aw ipd finalize`. Never push.
