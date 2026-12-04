---
id: lqmca6
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/lqmca6.jsonl; use `aw show lqmca6`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to spec, backlog, authoring, lifecycle, and plan-index readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Read and lifecycle helpers in `specs.py`, `backlog.py`, `ipd_authoring.py`, `ipd_lifecycle.py`, `plans_index.py`, `plans_archive.py`, and `plans_refs.py` still reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1) through six-character `is_valid_id6` / `ID6_RE` checks and `PLAN-[0-9a-z]{6}` regexes.

## Scope

Update read, validation, citation, and lifecycle-lookup sites in `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py` (read site `_declared_plan_id` only), `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, and `agent_workflows/plans_refs.py` to use `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_lifecycle_readers.py` (8 work files). EXCLUDES minting and mnemonic `<setid>` enforcement in `specs.py`/`backlog.py`/`ipd_authoring.py` (owned by Order 14 `rk33e8`) and prompt/research/status/meta readers (`99gqto`, `cwo5ru`).

## Goal

Ensure spec, backlog, plan-lifecycle, plan-index, plan-archive, and plan-reference read paths operate cleanly on both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifacts without modifying issuance behavior (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format spec, backlog, and plan-lifecycle readers

- [ ] E-01 Update read/validation sites in `agent_workflows/specs.py`, `agent_workflows/backlog.py`, and `agent_workflows/ipd_authoring.py` to accept both canonical artifact ID forms via `artifact_core.is_valid_artifact_id` (spec `2aqq1c` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/specs.py`: switch `core.is_valid_id6` to `core.is_valid_artifact_id` in `companion_log_path` (line 373), `read_spec_state` (line 405), `run_migrate` (line 1089), `run_note` (line 1238), and `_existing_spec_ids` (line 1287); leave `run_new` minting/setid logic for Order 14 (`rk33e8`).
  - `agent_workflows/backlog.py`: switch `core.is_valid_id6` to `core.is_valid_artifact_id` in `companion_log_path` (line 440), `read_item_state` (line 469), `_validate_backlog_fields` (line 569), and `run_check` (line 1792); leave `run_new` minting/setid logic for Order 14 (`rk33e8`).
  - `agent_workflows/ipd_authoring.py`: switch `_core.ID6_RE.fullmatch` in `_declared_plan_id` (line 363) to `_core.is_valid_artifact_id`; leave `run_scaffold` and backfill minting for Order 14 (`rk33e8`).
  - Depends on: none
  - Expected outcome: Reading, validating, noting, and checking specs, backlog items, and plans carrying `43bim-tox82` or legacy `id6` succeeds cleanly while rejecting malformed IDs.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, and `agent_workflows/plans_refs.py` to accept both canonical artifact ID forms (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/ipd_lifecycle.py`: switch `is_valid_id6` to `is_valid_artifact_id` in `_resolve_plan_state` (line 257), `begin` (line 2285), and `is_own_meta_log_path` (line 3416).
  - `agent_workflows/plans_index.py`: switch `_core.is_valid_id6` to `_core.is_valid_artifact_id` in `plan_entry` (lines 241, 270); update `_PLAN_ID_CITE_RE` (line 383) to `re.compile(rf"\bPLAN-({_core.ARTIFACT_ID_PATTERN})(?!\w)", re.ASCII)` so `PLAN-43bim-tox82` citations match without matching `PLAN-43bim-tox820`.
  - `agent_workflows/plans_archive.py`: switch `_core.is_valid_id6` in `plan_shard_move` (line 162) to `_core.is_valid_artifact_id`.
  - `agent_workflows/plans_refs.py`: switch `_core.is_valid_id6` in `_read_id` (line 57) and `_find_plan_by_id` (line 61) to `_core.is_valid_artifact_id`.
  - Depends on: E-01
  - Expected outcome: Plan `begin`/`finalize` state resolution, own-meta-log detection, plan indexing/citation scanning, weekly archival moves, and ID lookup handle both `43bim-tox82` and legacy `id6`.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_lifecycle_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) exercising `43bim-tox82`, legacy `id6`, and malformed-ID rejections across the seven updated reader modules (`specs`, `backlog`, `ipd_authoring`, `ipd_lifecycle`, `plans_index`, `plans_archive`, and `plans_refs`) (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_lifecycle_readers.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted spec/backlog/lifecycle/index tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `specs.py`, `backlog.py`, and `ipd_authoring.py` hold both read paths (updated here so `aw check` and `aw attention` work end-to-end before writer rollout) and creation/minting paths (updated in Order 14 `rk33e8` after the allocator lands in Order 13 `ffuujj`).
- `ipd_lifecycle.is_own_meta_log_path` validates `.aw/records/meta/<id>.jsonl` ownership during plan commits and must recognize `43bim-tox82.jsonl`.
- `plans_index._PLAN_ID_CITE_RE` uses `\bPLAN-([0-9a-z]{6})\b`; switching to `ARTIFACT_ID_PATTERN` with `(?!\w)` and `re.ASCII` prevents partial prefix matches.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Seven spec/backlog/lifecycle/plan-index modules reject `id10` on read and lookup | `specs.read_spec_state`, `backlog.read_item_state`, `ipd_authoring._declared_plan_id`, `ipd_lifecycle.is_own_meta_log_path`, `plans_index._PLAN_ID_CITE_RE`, `plans_archive.plan_shard_move`, `plans_refs._find_plan_by_id` | Switch all seven modules' read/validation sites to `artifact_core` dual-format helpers while keeping minting unchanged |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["specs, backlog, ipd_authoring: switch read and validation sites to is_valid_artifact_id"] --> B["ipd_lifecycle, plans_index, plans_archive, plans_refs: dual-format lifecycle and index readers"]
    B --> C["tests/test_artifact_id_lifecycle_readers.py: mixed-format behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Switch read/validation `is_valid_id6` / `ID6_RE` checks in `specs.py`, `backlog.py`, and `ipd_authoring.py` to `artifact_core.is_valid_artifact_id`.
2. Update `ipd_lifecycle.py`, `plans_index.py`, `plans_archive.py`, and `plans_refs.py` for dual-format artifact IDs.
3. Add `tests/test_artifact_id_lifecycle_readers.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Prompt, research, set-record, status, and meta CLI read sites: owned by Order 09 (`99gqto`).
  - Carrier: 99gqto
- Minting and mnemonic `<setid>` enforcement in `specs.py`, `backlog.py`, and `ipd_authoring.py`: owned by Order 14 (`rk33e8`).
  - Carrier: rk33e8

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file); issuance remains legacy `id6`.
- Under-scope: none. Every read/validation site across these seven modules is covered.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_lifecycle_readers.py tests/test_specs_verbs.py tests/test_backlog.py tests/test_ipd_authoring.py tests/test_ipd_lifecycle_cli.py tests/test_plans_index.py`
- `ruff check` and `ruff format --check` on `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, `agent_workflows/plans_refs.py`, and `tests/test_artifact_id_lifecycle_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_specs_verbs.py tests/test_backlog.py tests/test_ipd_authoring.py` plus test nodes in `tests/test_artifact_id_lifecycle_readers.py` proving `specs`, `backlog`, and `ipd_authoring._declared_plan_id` read and validate `43bim-tox82` and legacy `id6` while rejecting malformed IDs (spec `2aqq1c` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_ipd_lifecycle_cli.py tests/test_plans_index.py` plus test nodes in `tests/test_artifact_id_lifecycle_readers.py` proving `ipd_lifecycle` (`_resolve_plan_state`, `begin`, `is_own_meta_log_path`), `plans_index` (`plan_entry`, `PLAN-43bim-tox82`), `plans_archive.plan_shard_move`, and `plans_refs._find_plan_by_id` work for both formats (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_lifecycle_readers.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_lifecycle_readers.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:ijwsb7` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/lqmca6.jsonl`, inspected with `aw show lqmca6`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit lqmca6 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize lqmca6 --apply` (never raw `git mv`).
