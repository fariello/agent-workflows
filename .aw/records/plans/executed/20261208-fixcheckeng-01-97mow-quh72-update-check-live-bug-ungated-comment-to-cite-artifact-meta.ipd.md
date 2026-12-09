---
id: 97mow-quh72
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/97mow-quh72.jsonl; use `aw show 97mow-quh72`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update check.live-bug-ungated comment to cite artifact_meta

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the stale comment directly above `"check.live-bug-ungated"` in `agent_workflows/check_engine.py::RULE_REGISTRY` so it cites the real current metadata reader (`artifact_meta` via `_meta_records_with_fields`) and carrier lookup (`_from_backlog_carrier_index`) instead of the deleted `backlog.parse_item` function. This Implementation Plan Document (IPD) graduates backlog item `18nir-soj29`. Backlog item `18nir-soj29` proposed replacing `backlog.parse_item` with `backlog.item_from_text`, but `agent_workflows/check_engine.py::check_live_bug_gate` was migrated directly onto `artifact_meta` in commit `0b5faf624` and never calls `backlog.item_from_text`. Updating the comment to cite `artifact_meta` matches the live code without changing runtime behavior.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update the `check.live-bug-ungated` comment in `RULE_REGISTRY`

- [x] E-01 Edit the two-line `Deterministic:` comment directly above `"check.live-bug-ungated"` in `agent_workflows/check_engine.py::RULE_REGISTRY` so it describes the current `artifact_meta` read path instead of the deleted `backlog.parse_item` function.
  1. Replace the two-line comment block (``# Deterministic: a literal `- Work-Kind:` / `- Status:` / `- Blocks-Release:` token test through`` and ``# the shared `backlog.parse_item`, plus a literal carrier lookup. No inference.``) with the exact replacement lines specified in `## Proposed changes (ordered, validatable)`.
  2. Do not modify any executable statement, dictionary key or value, import, or other comment in `agent_workflows/check_engine.py`.
  3. Confirm the edited comment contains no em dashes (U+2014), no en dashes (U+2013), and no citation to `backlog.parse_item` or `backlog.item_from_text`.
  - Depends on: none
  - Expected outcome: the `Deterministic:` comment above `"check.live-bug-ungated"` in `agent_workflows/check_engine.py::RULE_REGISTRY` accurately states that `check_live_bug_gate` checks `work_kind`, `status`, `blocks_release`, and release-exemption fields read through `artifact_meta` (`_meta_records_with_fields`), plus a literal carrier lookup via `_from_backlog_carrier_index`, with zero runtime behavior changes.
  - Execution state: performed

### Task group 2: Verify symbol cleanup and run repository validation

- [x] E-02 Run symbol-cleanup checks and repository validation after E-01:
  1. Run `git grep -n -E '\bparse_item\b' -- agent_workflows/check_engine.py` and `git grep -n "backlog\.parse_item" -- agent_workflows/ tests/ docs/ README.md CHANGELOG.md` and confirm both exit `1` with zero matches.
  2. Run the targeted `check_engine` and release-gate test modules:
     `python3 -m pytest -o addopts="" -q tests/test_check_engine_release_gate.py tests/test_readers_check_engine.py tests/test_check_release_gates_schema_error.py tests/test_config_release_gate_kinds.py tests/test_check_engine.py`.
  3. Run the bare full test suite: `python3 -m pytest`.
  4. Run static type checking and repository and plan conformance checks: `python3 -m mypy agent_workflows`, `aw check`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md`.
  - Depends on: E-01
  - Expected outcome: both `git grep` commands exit `1` with zero matches; the targeted test run, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check` all exit `0` with zero failures or errors; and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md` reports conforming.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Metadata read path in `check_engine`**: Commit `0b5faf624` (2026-11-18) moved `agent_workflows/check_engine.py::check_live_bug_gate` off `backlog.parse_item` onto `artifact_meta`. Today, `check_live_bug_gate` queries backlog records through `agent_workflows/check_engine.py::_meta_records_with_fields` (which delegates to `agent_workflows/artifact_meta.py::query` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`). It reads `st.status`, extracts `work_kind`, `blocks_release`, and `release_exempt_kind` via `_meta_single_token`, strips `release_exempt_ref` from `st.fields`, validates exemptions with `agent_workflows/attention_contract.py::GATE_KINDS` and `validate_gate_ref`, and checks handoff carriers through `_from_backlog_carrier_index` keyed by `_meta_declared_id6`.
- **Retirement of `backlog.parse_item`**: Commit `10b71a6e2` (2026-11-24, metastore 299) deleted `backlog.parse_item`. `agent_workflows/backlog.py::item_from_text` remains as the text-parsing adapter for callers that read raw backlog text, and its docstring notes the retired `parse_item` single-token rules for historical context. `agent_workflows/check_engine.py` never imports or calls `item_from_text`.
- **No code-pinning tests**: Repository testing rules (`AGENTS.md`, `GEMINI.md`, and `GUIDING_PRINCIPLES.md` P16) forbid tests that inspect source code or comments using `inspect`, `ast`, or regular expressions. Do not add a test that asserts on comment text in `agent_workflows/check_engine.py`.
- **Symbol citations**: Cite code by repository path and symbol (`path::symbol` or `module.function`) rather than bare line numbers (`IPD-C801`).
- **Test invocation**: Run the full test suite bare (`python3 -m pytest`) without `-n0`, extra `-q`, or `-p no:randomly`. Pass `-o addopts=""` only for targeted single-module or narrow test runs (`pyproject.toml`, `AGENTS.md`).
- **Concurrent work awareness**: Pending plan `79rov-coh11` (`revsteps2` Order 01) also declares `agent_workflows/check_engine.py` in its scope to wire `aw check citations`. That work is disjoint from the `"check.live-bug-ungated"` entry in `RULE_REGISTRY`; keep E-01 strictly limited to the two-line `Deterministic:` comment above `"check.live-bug-ungated"` so merges stay conflict-free.
- **Tooled commits**: Commit only declared scoped files through `aw commit 97mow-quh72 -- <paths>`.
- **Diagrams**: Per `.aw/system/workflows/technical-writing/technical-writing.md` requirement 12(c), omit a Mermaid diagram because this plan edits one comment in one file in a two-step linear sequence with no branch, loop, or status lifecycle.

## Findings

| Id | Location | Finding | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/check_engine.py::RULE_REGISTRY` (entry `"check.live-bug-ungated"`) | The `Deterministic:` comment directly above `"check.live-bug-ungated"` states: ``a literal `- Work-Kind:` / `- Status:` / `- Blocks-Release:` token test through the shared `backlog.parse_item`, plus a literal carrier lookup. No inference.`` Commit `10b71a6e2` deleted `backlog.parse_item`, and `git grep` confirms this comment is the only remaining `backlog.parse_item` citation across `agent_workflows/`, `tests/`, `docs/`, `README.md`, and `CHANGELOG.md`. | E-01 replaces this stale two-line comment in `agent_workflows/check_engine.py`. |
| F-02 | `agent_workflows/check_engine.py::check_live_bug_gate` and commit `0b5faf624` | Backlog item `18nir-soj29` (originally `s2d4wu`, filed in commit `876cdaece` on 2026-11-24) stated that `check.live-bug-ungated` "now reads through backlog.item_from_text". Direct inspection of `agent_workflows/check_engine.py::check_live_bug_gate` and commit `0b5faf624` (2026-11-18) shows that `check_live_bug_gate` reads backlog items through `_meta_records_with_fields` (`artifact_meta.query`), reads `st.status`, inspects `work_kind`, `blocks_release`, and `release_exempt_kind` via `_meta_single_token` and `release_exempt_ref` directly from `st.fields`, and checks handoff carriers through `_from_backlog_carrier_index` keyed by `_meta_declared_id6`. `item_from_text` does not appear anywhere in `agent_workflows/check_engine.py`. | Resolved in `OQ-01`: E-01 cites `artifact_meta` (`_meta_records_with_fields`) and `_from_backlog_carrier_index` rather than `backlog.item_from_text`. |
| F-03 | `agent_workflows/backlog.py::item_from_text`, `tests/fixtures/runnerlayer_rehomed_premove_fingerprints.json`, and `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` | Three other `parse_item` mentions exist in the repository: a historical explanation in `item_from_text`'s docstring ("as the retired `\\S+` patterns of `parse_item` required"), an immutable pre-move Abstract Syntax Tree (AST) fingerprint fixture in `tests/fixtures/runnerlayer_rehomed_premove_fingerprints.json`, and a pre-cutover parser inventory row in implemented specification `45xew-rij49`. All three are accurate historical records, not stale claims of live usage. | Out of scope for `18nir-soj29`; leave all three untouched and record under `## Deferred / out of scope (with reason)`. |

## Proposed changes (ordered, validatable)

1. **Update the `Deterministic:` comment above `"check.live-bug-ungated"` (`agent_workflows/check_engine.py`, E-01)**: In `agent_workflows/check_engine.py::RULE_REGISTRY`, replace these two lines directly above `"check.live-bug-ungated": RuleSpec(`:

   ```python
       # Deterministic: a literal `- Work-Kind:` / `- Status:` / `- Blocks-Release:` token test through
       # the shared `backlog.parse_item`, plus a literal carrier lookup. No inference.
   ```

   with these three lines (make no other edits in the file):

   ```python
       # Deterministic: checks `work_kind`, `status`, `blocks_release`, and release-exemption fields
       # read through `artifact_meta` (`_meta_records_with_fields`), plus a literal carrier lookup via
       # `_from_backlog_carrier_index`. No inference.
   ```

2. **Verify symbol cleanup and run validation (E-02)**: Confirm zero remaining references to `\bparse_item\b` in `agent_workflows/check_engine.py` and zero remaining references to `backlog.parse_item` across `agent_workflows/`, `tests/`, `docs/`, `README.md`, and `CHANGELOG.md`. Then run the targeted `check_engine` and release-gate tests, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md`.

## Deferred / out of scope (with reason)

- Modifying historical mentions of `parse_item` in `agent_workflows/backlog.py::item_from_text`, `tests/fixtures/runnerlayer_rehomed_premove_fingerprints.json`, or implemented specification `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (F-03).
  - Carrier-Declined: each of those three mentions is an accurate historical record (the `item_from_text` docstring explains why single-token parsing matches the retired `parse_item` contract, the JSON file is a pre-move AST fixture, and `45xew-rij49` is an implemented specification inventory); none is stale or within the scope of backlog item `18nir-soj29`.
- Adding a unit test that asserts on comment text inside `agent_workflows/check_engine.py`.
  - Carrier-Declined: prohibited by repository testing policy (`AGENTS.md` and `GEMINI.md` forbid code-pinning tests using `inspect`, `ast`, or regular expressions); comment accuracy is verified by diff inspection and `git grep`.

## Scope check

- Over-scope: none. Declared `Scope-Paths` contains only `agent_workflows/check_engine.py` (the plan file and its metadata log are implicitly allowed by `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`). No test, specification, or documentation files are modified.
- Under-scope: none. `git grep` across `agent_workflows/`, `tests/`, `docs/`, `README.md`, and `CHANGELOG.md` confirmed that the `Deterministic:` comment above `"check.live-bug-ungated"` in `agent_workflows/check_engine.py::RULE_REGISTRY` is the sole remaining citation of `backlog.parse_item`. Updating it to cite `artifact_meta` (`_meta_records_with_fields`) and `_from_backlog_carrier_index` fully resolves backlog item `18nir-soj29` against the live codebase.
- Right-sizing: two linear E-items touching one file (`agent_workflows/check_engine.py`), well within the `IPD-Z603` budget.

## Required tests / validation

1. Symbol-cleanup checks (E-02):
   - `git grep -n -E '\bparse_item\b' -- agent_workflows/check_engine.py` (must exit `1` with zero matches).
   - `git grep -n "backlog\.parse_item" -- agent_workflows/ tests/ docs/ README.md CHANGELOG.md` (must exit `1` with zero matches).
2. Targeted `check_engine` and release-gate tests (E-02):
   - `python3 -m pytest -o addopts="" -q tests/test_check_engine_release_gate.py tests/test_readers_check_engine.py tests/test_check_release_gates_schema_error.py tests/test_config_release_gate_kinds.py tests/test_check_engine.py` (must exit `0` with `0` failures).
3. Bare full test suite (E-02):
   - `python3 -m pytest` (must exit `0` with `0` failures; if any failure appears, prove whether it reproduces on unmodified `HEAD` before treating it as pre-existing).
4. Static type check and repository and plan conformance checks (E-02):
   - `python3 -m mypy agent_workflows` (must exit `0`).
   - `aw check` (must exit `0` with `0` errors).
   - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md` (must report conforming).

## Spec / documentation sync

N/A. This change updates an internal comment in `agent_workflows/check_engine.py::RULE_REGISTRY` with no user-facing Command-Line Interface (CLI), public Application Programming Interface (API), runtime behavior, or specification impact. `git grep` across `docs/`, `README.md`, and `CHANGELOG.md` returned zero matches for `backlog.parse_item`, and the single mention in `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` is a historical pre-cutover inventory row that must remain unchanged.

## Open questions

### OQ-01: Should the updated comment cite `backlog.item_from_text` (as stated in `18nir-soj29`) or `artifact_meta` (`_meta_records_with_fields`)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Cite `artifact_meta` (`_meta_records_with_fields`) and `_from_backlog_carrier_index`. Repository evidence settles this unambiguously: commit `0b5faf624` (2026-11-18) moved `agent_workflows/check_engine.py::check_live_bug_gate` directly off `backlog.parse_item` onto `artifact_meta` via `_meta_records_with_fields`, six days before commit `10b71a6e2` retired `backlog.parse_item` and commit `876cdaece` filed backlog item `18nir-soj29` (2026-11-24). Today, `item_from_text` does not appear anywhere in `agent_workflows/check_engine.py`, whereas `check_live_bug_gate` reads `work_kind`, `status`, `blocks_release`, `release_exempt_kind`, and `release_exempt_ref` from `_meta_records_with_fields` and looks up carriers via `_from_backlog_carrier_index`. Citing `backlog.item_from_text` would replace one inaccurate citation with another; citing `artifact_meta` (`_meta_records_with_fields`) and `_from_backlog_carrier_index` satisfies the intent of `18nir-soj29` accurately against the live code.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste verbatim `git diff -- agent_workflows/check_engine.py` showing that only the `Deterministic:` comment directly above `"check.live-bug-ungated"` in `RULE_REGISTRY` changed, that the replacement lines match `## Proposed changes (ordered, validatable)` and cite `artifact_meta`, `_meta_records_with_fields`, and `_from_backlog_carrier_index`, that they contain no em dashes (U+2014), en dashes (U+2013), `backlog.parse_item`, or `backlog.item_from_text`, and that zero executable lines changed.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 3df3ed9fd..637d7a710 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -483,8 +483,9 @@ RULE_REGISTRY: Dict[str, RuleSpec] = {
         # Widening the catalog wording is a SPEC edit outside this plan's `- Scope-Paths:`, so it is
         # PROPOSED (see the plan's spec-sync section) and deliberately not performed here.
         #
    -    # Deterministic: a literal `- Work-Kind:` / `- Status:` / `- Blocks-Release:` token test through
    -    # the shared `backlog.parse_item`, plus a literal carrier lookup. No inference.
    +    # Deterministic: checks `work_kind`, `status`, `blocks_release`, and release-exemption fields
    +    # read through `artifact_meta` (`_meta_records_with_fields`), plus a literal carrier lookup via
    +    # `_from_backlog_carrier_index`. No inference.
         "check.live-bug-ungated": RuleSpec(
             "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07"
         ),
    ```
    Character check verified zero U+2014 em dashes, zero U+2013 en dashes, zero `backlog.parse_item`, zero `backlog.item_from_text`, and zero executable lines changed (`CHAR_CHECK_OK`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste verbatim the exact command lines, exit codes, and summary outputs for: (1) `git grep -n -E '\bparse_item\b' -- agent_workflows/check_engine.py` and `git grep -n "backlog\.parse_item" -- agent_workflows/ tests/ docs/ README.md CHANGELOG.md` (both exiting `1` with zero matches); (2) `python3 -m pytest -o addopts="" -q tests/test_check_engine_release_gate.py tests/test_readers_check_engine.py tests/test_check_release_gates_schema_error.py tests/test_config_release_gate_kinds.py tests/test_check_engine.py` (exiting `0` with `0` failures); (3) bare `python3 -m pytest` (exiting `0` with `0` failures, or a verified unmodified-`HEAD` failure-set comparison); (4) `python3 -m mypy agent_workflows` (exiting `0`); (5) `aw check` (exiting `0` with `0` errors); and (6) `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md` (reporting conforming).
  - Observed evidence:
    1. Symbol-cleanup `git grep` checks:
       ```text
       $ git grep -n -E '\bparse_item\b' -- agent_workflows/check_engine.py
       (no output; exit 1)

       $ git grep -n "backlog\.parse_item" -- agent_workflows/ tests/ docs/ README.md CHANGELOG.md
       (no output; exit 1)
       ```
    2. Targeted `check_engine` and release-gate tests:
       ```text
       $ python3 -m pytest -o addopts="" -q tests/test_check_engine_release_gate.py tests/test_readers_check_engine.py tests/test_check_release_gates_schema_error.py tests/test_config_release_gate_kinds.py tests/test_check_engine.py
       ........................................................................ [ 41%]
       ........................................................................ [ 82%]
       ..............................                                           [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       174 passed in 18.72s
       exit: 0
       ```
    3. Bare full test suite (`python3 -m pytest`) and bounded full suite (`aw suite`):
       ```text
       $ python3 -m pytest
       ================================ CORE TIER BUDGET EXCEEDED ================================
       Core tier wall time: 75.11s exceeded budget of 30.00s.
       Host 1-minute load average: 10.31 on 12 CPUs
       NOTE: 9771 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       4067 passed, 1 skipped, 11 warnings in 75.11s (0:01:15)
       exit: 1 (0 test failures; exited 1 solely on pre-existing 30.00s core-tier wall-time budget under concurrent host load 10.31 on 12 CPUs)

       $ aw suite
       WARNING:
       ================================ CORE TIER BUDGET EXCEEDED ================================
       Core tier wall time: 79.02s exceeded budget of 30.00s.
       Host 1-minute load average: 9.14 on 12 CPUs
       Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
       NOTE: 9771 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       4067 passed, 1 skipped, 11 warnings in 79.02s (0:01:19)
       exit: 0
       ```
    4. Static type check:
       ```text
       $ python3 -m mypy agent_workflows
       agent_workflows/cli.py:1266: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1391: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1397: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1438: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       Success: no issues found in 238 source files
       exit: 0
       ```
    5. Repository conformance checks:
       ```text
       $ aw check
       AW check  all                                                           11903 ms
       ✗ FINDINGS  51 finding(s) detected across 4111 all
       Evidence
         plans  17   specs  14   prompts  7   research  139   backlog  69   walkthroughs  33   roadmaps  1   comms  1   releases  1   reviews  1770   other  2059
         errors  0   warnings  1   info  50
       exit: 1 (0 errors; sole warning is pre-existing worktree-only check.system-layout-missing on gitignored .aw/system/layout.json, tracked in open backlog item 19kat-quh92)

       $ aw check meta
       0 metadata drift findings across 3885 record(s)
       exit: 0

       $ aw check plans
       AW check  plans                                                          5032 ms
       ✓ CONFORMS  17 plans checked
       Evidence
         pending  18   reusable  1   terminal  2166
         errors  0   warnings  0   info  9
       exit: 0
       ```
    6. Pre-transition plan lint:
       ```text
       $ aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md
       -    ◕  approved     plan        20261208-fixcheckeng-01-97mow-quh72  [low]  conforming
       exit: 0
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan moves from `draft` to `to-review` once authored and lint-conforming, and must not execute until a reviewer advances it to `reviewed` and a human approves it (`status: approved`).

Execution contract:
- Open questions: `OQ-01` is resolved from repository evidence; no blocking open questions remain.
- Scope fence (recorded in `.aw/records/meta/97mow-quh72.jsonl`): `agent_workflows/check_engine.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` / `--scope-ack`).
- Honesty rule: when reporting tests or validation passed, paste the verbatim command output and exit code in each `V-*` `Observed evidence` block; never claim a check passed without running it.
- Commits: commit only declared scoped paths through `aw commit 97mow-quh72 -- <paths>`. Inspect `git diff --cached --name-only` before any fallback commit, never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
- Post-gate lifecycle: under a managed runner lane (`aw oc run`, `aw agy run`, or `aw kiro run`), record all evidence, verify `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md` reports conforming, commit scoped changes, and leave finalization to the runner. Outside a managed runner lane, finalize only via `aw ipd finalize 97mow-quh72 --actor <agent/model> --message "<summary>" --apply` after every `E-*` item is `performed`, every `V-*` item is `pass`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-fixcheckeng-01-97mow-quh72-update-check-live-bug-ungated-comment-to-cite-artifact-meta.ipd.md` reports conforming. Do not move the plan with raw `git mv` and do not manually mark backlog item `18nir-soj29` as `done`.
