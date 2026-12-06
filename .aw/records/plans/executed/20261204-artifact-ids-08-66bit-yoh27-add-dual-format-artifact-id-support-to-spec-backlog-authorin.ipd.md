---
id: 66bit-yoh27
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/66bit-yoh27.jsonl; use `aw show 66bit-yoh27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to spec, backlog, authoring, lifecycle, and plan-index readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Read and lifecycle helpers in `specs.py`, `backlog.py`, `ipd_authoring.py`, `ipd_lifecycle.py`, `plans_index.py`, `plans_archive.py`, and `plans_refs.py` still reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1) through six-character `is_valid_id6` / `ID6_RE` checks and the `plans_index._PLAN_ID_CITE_RE` `PLAN-[0-9a-z]{6}` citation regex.

## Scope

Update read, validation, citation, and lifecycle-lookup sites in `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py` (read site `_declared_plan_id` only), `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, and `agent_workflows/plans_refs.py` to use `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_lifecycle_readers.py` (8 work files). EXCLUDES minting and mnemonic `<setid>` enforcement in `specs.py`/`backlog.py`/`ipd_authoring.py` (owned by Order 14 `51sup-roz29`) and prompt/research/status/meta readers (`30zam-viv94`, `46guc-fag89`).

## Goal

Ensure spec, backlog, plan-lifecycle, plan-index, plan-archive, and plan-reference read paths operate cleanly on both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifacts without modifying issuance behavior (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format spec, backlog, and plan-lifecycle readers

- [x] E-01 Update read/validation sites in `agent_workflows/specs.py`, `agent_workflows/backlog.py`, and `agent_workflows/ipd_authoring.py` to accept both canonical artifact ID forms via `artifact_core.is_valid_artifact_id` (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/specs.py`: switch `core.is_valid_id6` to `core.is_valid_artifact_id` in `companion_log_path` (line 373), `read_spec_state` (line 405), `run_migrate` (line 1089), `run_note` (line 1238), and `_existing_spec_ids` (line 1287); leave `run_new` minting/setid logic for Order 14 (`51sup-roz29`).
  - `agent_workflows/backlog.py`: switch `core.is_valid_id6` to `core.is_valid_artifact_id` in `companion_log_path` (line 440), `read_item_state` (line 469), `_validate_backlog_fields` (line 569), and `run_check` (line 1792), keeping the rule id `backlog.id-invalid` unchanged and rewording its message "missing/invalid id6" to "missing/invalid artifact id"; leave `run_new` minting/setid logic for Order 14 (`51sup-roz29`).
  - `agent_workflows/ipd_authoring.py`: switch `_core.ID6_RE.fullmatch` in `_declared_plan_id` (line 363) to `_core.is_valid_artifact_id`; leave `run_scaffold` minting for Order 14 (`51sup-roz29`) and leave the `- Id:` backfill mint (`backfill_plan_ids`, `_backfill_id`) unchanged (see `## Deferred / out of scope`). This is the guard `insert_id_line`, `_backfill_id`, and `backfill_plan_ids` use to decide whether a plan already has an Id, so without it `aw ipd sync` could write a second, freshly minted `- Id:` into a plan that already carries `43bim-tox82`.
  - Every site above keeps strict whole-string validation (`is_valid_artifact_id`, never `normalize_artifact_id_lookup`), because `companion_log_path` and `read_spec_state` / `read_item_state` build `meta/<id>.jsonl` paths from file-supplied text and must not accept case-folded, compact, or whitespace-padded spellings.
  - Depends on: none
  - Expected outcome: Reading, validating, noting, and checking specs, backlog items, and plans carrying `43bim-tox82` or legacy `id6` succeeds cleanly while rejecting malformed IDs, and `ipd_authoring.insert_id_line` leaves a plan that already declares `43bim-tox82` unchanged (returns `None`).
  - Execution state: performed

- [x] E-02 Update `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, and `agent_workflows/plans_refs.py` to accept both canonical artifact ID forms (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/ipd_lifecycle.py`: switch `is_valid_id6` to `is_valid_artifact_id` in `_resolve_plan_state` (line 257), `begin` (line 2285), and `is_own_meta_log_path` (line 3416); reword the `begin` refusal "has no valid 6-char '- Id:' handle" to name a valid artifact Id instead of a 6-char one.
  - `agent_workflows/plans_index.py`: switch `_core.is_valid_id6` to `_core.is_valid_artifact_id` in `plan_entry` (lines 241, 270) and reword the `id-invalid` drift message "is not a 6-char base36 token" to name both accepted forms; update `_PLAN_ID_CITE_RE` (line 383) to `re.compile(rf"\bPLAN-({_core.ARTIFACT_ID_PATTERN})(?!\w)", re.ASCII)` so `_plan_cite_matcher` matches `PLAN-43bim-tox82` without matching `PLAN-43bim-tox820`. Note: `_plan_cite_matcher` has no caller today; the live dangling-citation path in `check_drift` uses `artifact_refs.make_cite_matcher("PLAN")` (dual-format via Order 01 `93day-tot39`) against `current_ids` built from `plan_entry`, so the `plan_entry` fix is what stops a cited `PLAN-43bim-tox82` from being reported as a dangling citation.
  - `agent_workflows/plans_archive.py`: switch `_core.is_valid_id6` in `plan_shard_move` (line 162) to `_core.is_valid_artifact_id`.
  - `agent_workflows/plans_refs.py`: switch `_core.is_valid_id6` in `_read_id` (line 57) and `_find_plan_by_id` (line 61) to `_core.is_valid_artifact_id`.
  - Depends on: E-01
  - Expected outcome: Plan `begin`/`finalize` state resolution, own-meta-log detection, plan indexing/citation scanning, weekly archival moves, and ID lookup handle both `43bim-tox82` and legacy `id6`.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_lifecycle_readers.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) exercising `43bim-tox82`, legacy `id6`, and malformed-ID rejections across the seven updated reader modules (`specs`, `backlog`, `ipd_authoring`, `ipd_lifecycle`, `plans_index`, `plans_archive`, and `plans_refs`) (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2). Build fixtures in `tmp_path` record trees; cover at minimum:
  - `specs.companion_log_path` / `specs.read_spec_state` and `backlog.companion_log_path` / `backlog.read_item_state` resolve `meta/43bim-tox82.jsonl` and `meta/<legacy id6>.jsonl`, and return `None` / no state for the malformed AC-1 spellings `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, `43bimtox82`, and `43bim-tox82\n`.
  - `backlog._validate_backlog_fields` emits no `backlog.id-invalid` drift for `43bim-tox82` or a legacy `id6`, and emits it for `43BIM-TOX82`.
  - `ipd_authoring._declared_plan_id` returns `43bim-tox82`, and `ipd_authoring.insert_id_line` returns `None` for a plan already declaring it.
  - `ipd_lifecycle._resolve_plan_state` loads the state from `meta/43bim-tox82.jsonl`; `ipd_lifecycle.begin` on a `tmp_path` git repository whose plan declares `43bim-tox82` does not return the invalid-Id refusal (it may still refuse at a later, unrelated check), and does return it for a plan declaring `43BIM-TOX82`.
  - `ipd_lifecycle.is_own_meta_log_path(".aw/records/meta/43bim-tox82.jsonl", <plan rel>, plan_id="43bim-tox82")` is `True`, is `False` for another plan's log, and is `False` for `plan_id="43BIM-TOX82"`.
  - `plans_index.plan_entry` returns `plan_id == "43bim-tox82"` with no `id-invalid` drift; `plans_index._plan_cite_matcher` extracts `43bim-tox82` from `PLAN-43bim-tox82,` and nothing from `PLAN-43bim-tox820`.
  - `plans_archive.plan_shard_move` on a terminal-root plan (for example under `executed/`) declaring `43bim-tox82`, called with `_states={}` so the text-fallback branch runs, returns a `ShardMove` whose `plan_id` is `43bim-tox82`; `plans_refs._find_plan_by_id` returns the `43bim-tox82` plan and returns `None` for `43BIM-TOX82`.
  - Each module also keeps one legacy-`id6` case passing, so the change is proven additive (spec `76yeh-wib20` R5.2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_lifecycle_readers.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted spec/backlog/lifecycle/index tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `specs.py`, `backlog.py`, and `ipd_authoring.py` hold both read paths (updated here so `aw check` and `aw attention` work end-to-end before writer rollout) and creation/minting paths (updated in Order 14 `51sup-roz29` after the allocator lands in Order 13 `77wuy-hek50`).
- `ipd_lifecycle.is_own_meta_log_path` validates `.aw/records/meta/<id>.jsonl` ownership during plan commits and must recognize `43bim-tox82.jsonl`.
- `plans_index._PLAN_ID_CITE_RE` uses `\bPLAN-([0-9a-z]{6})\b`; switching to `ARTIFACT_ID_PATTERN` with `(?!\w)` and `re.ASCII` prevents partial prefix matches.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Seven spec/backlog/lifecycle/plan-index modules reject current-format (`MNCuVCu-CuVCuMN`) IDs on read and lookup | `specs.read_spec_state`, `backlog.read_item_state`, `ipd_authoring._declared_plan_id`, `ipd_lifecycle.is_own_meta_log_path`, `plans_index._PLAN_ID_CITE_RE`, `plans_archive.plan_shard_move`, `plans_refs._find_plan_by_id` | Switch all seven modules' read/validation sites to `artifact_core` dual-format helpers while keeping minting unchanged |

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

- Prompt, research, set-record, status, and meta CLI read sites: owned by Order 09 (`30zam-viv94`).
  - Carrier: 30zam-viv94
- Minting and mnemonic `<setid>` enforcement in `specs.run_new`, `backlog.run_new`, and `ipd_authoring.run_scaffold`: owned by Order 14 (`51sup-roz29`).
  - Carrier: 51sup-roz29
- The `aw ipd sync` `- Id:` backfill mint in `ipd_authoring.backfill_plan_ids` and `ipd_authoring._backfill_id` (`_core.generate_id6` over `_core.global_id6s`): no Set child names it today (`51sup-roz29` covers `run_scaffold` only; `70xom-bav38` covers five other minters). Minting is outside this reader plan, and the gap was recorded on `70xom-bav38` (the "remaining minters" child) by a same-status note for its review to absorb or decline.
  - Carrier: 70xom-bav38

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file); issuance remains legacy `id6`.
- Under-scope: none. Every `is_valid_id6` / `ID6_RE` / `[0-9a-z]{6}` read or validation site across these seven modules is covered (re-derive at execution with `rg -n "is_valid_id6|ID6_RE|\[0-9a-z\]\{6\}" <the 7 modules>`, which must then report no match). The `_core.global_id6s` / `_core.generate_id6` calls in `ipd_authoring.backfill_plan_ids`, `ipd_authoring._backfill_id`, and the `_backfill_id` caller in the `aw ipd sync` path are mint sites and are not changed here (see `## Deferred / out of scope`).

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_lifecycle_readers.py tests/test_specs_verbs.py tests/test_backlog.py tests/test_backlog_log_format.py tests/test_ipd_authoring.py tests/test_ipd_lifecycle_cli.py tests/test_begin_dirty_gate_scope.py tests/test_plans_index.py tests/test_plans_archive.py tests/test_readers_record_modules.py` (regression coverage for existing legacy-`id6` behavior in every touched module: `test_backlog_log_format.py` pins `backlog.id-invalid`, `test_begin_dirty_gate_scope.py` drives `ipd_lifecycle.begin`, `test_plans_archive.py` drives `plans_archive`, and `test_readers_record_modules.py` drives `plans_refs._find_plan_by_id`)
- `ruff check` and `ruff format --check` on `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, `agent_workflows/plans_refs.py`, and `tests/test_artifact_id_lifecycle_readers.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_specs_verbs.py tests/test_backlog.py tests/test_backlog_log_format.py tests/test_ipd_authoring.py` plus test nodes in `tests/test_artifact_id_lifecycle_readers.py` proving `specs`, `backlog`, and `ipd_authoring._declared_plan_id` read and validate `43bim-tox82` and legacy `id6` while rejecting the malformed AC-1 spellings listed in E-03, and proving `ipd_authoring.insert_id_line` returns `None` for a plan already declaring `43bim-tox82` (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_specs_verbs.py tests/test_backlog.py tests/test_backlog_log_format.py tests/test_ipd_authoring.py:
    108 passed in 3.60s (0 unlisted slow tests)

    python3 -m pytest -vv tests/test_artifact_id_lifecycle_readers.py (E-01 nodes):
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders::test_companion_log_and_read_spec_state_accept_canonical_ids[43bim-tox82]
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders::test_companion_log_and_read_spec_state_accept_canonical_ids[99mu2h]
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders::test_companion_log_and_read_spec_state_reject_malformed_ids[03bim-tox82|43lim-tox82|43BIM-TOX82|43bimtox82|43bim-tox82\n] (5/5 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders::test_existing_spec_ids_collects_both_formats_and_skips_malformed
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders::test_run_note_appends_to_companion_log_for_both_formats[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestSpecsReaders::test_run_migrate_updates_companion_log_for_both_formats[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestBacklogReaders::test_companion_log_and_read_item_state_accept_canonical_ids[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestBacklogReaders::test_companion_log_and_read_item_state_reject_malformed_ids[03bim-tox82|43lim-tox82|43BIM-TOX82|43bimtox82|43bim-tox82\n] (5/5 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestBacklogReaders::test_validate_backlog_fields_accepts_both_canonical_formats[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestBacklogReaders::test_validate_backlog_fields_flags_malformed_ids_with_updated_wording[03bim-tox82|43lim-tox82|43BIM-TOX82|43bimtox82|43bim-tox82\n] (5/5 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestBacklogReaders::test_run_check_detects_duplicate_id10_and_passes_mixed_unique
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdAuthoringReaders::test_declared_plan_id_and_insert_id_line_guard_canonical_ids[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdAuthoringReaders::test_declared_plan_id_rejects_malformed_ids[03bim-tox82|43lim-tox82|43BIM-TOX82|43bimtox82] (4/4 PASSED)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_ipd_lifecycle_cli.py tests/test_begin_dirty_gate_scope.py tests/test_plans_index.py tests/test_plans_archive.py tests/test_readers_record_modules.py` plus test nodes in `tests/test_artifact_id_lifecycle_readers.py` proving `ipd_lifecycle` (`_resolve_plan_state`, `begin`, `is_own_meta_log_path`), `plans_index` (`plan_entry`, `_plan_cite_matcher` on `PLAN-43bim-tox82` versus `PLAN-43bim-tox820`), `plans_archive.plan_shard_move`, and `plans_refs._find_plan_by_id` work for both formats and reject `43BIM-TOX82` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    python3 -m pytest -v tests/test_ipd_lifecycle_cli.py tests/test_begin_dirty_gate_scope.py tests/test_plans_index.py tests/test_plans_archive.py tests/test_readers_record_modules.py:
    132 passed in 7.92s (0 unlisted slow tests)

    python3 -m pytest -vv tests/test_artifact_id_lifecycle_readers.py (E-02 nodes):
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdLifecycleReaders::test_resolve_plan_state_loads_companion_log[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdLifecycleReaders::test_resolve_plan_state_rejects_malformed_ids[03bim-tox82|43lim-tox82|43BIM-TOX82|43bimtox82|43bim-tox82\n] (5/5 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdLifecycleReaders::test_begin_accepts_canonical_ids_past_id_validation[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdLifecycleReaders::test_begin_refuses_uppercase_malformed_id_with_updated_wording
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestIpdLifecycleReaders::test_is_own_meta_log_path_handles_both_formats_and_rejects_other_or_malformed[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansIndexReaders::test_plan_entry_accepts_both_formats_log_backed_and_text_fallback[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansIndexReaders::test_plan_entry_emits_id_invalid_with_dual_format_message
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansIndexReaders::test_plan_cite_matcher_extracts_id10_and_id6_without_prefix_leak
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansIndexReaders::test_check_drift_recognizes_plan_id10_citation_as_live
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansArchiveReaders::test_plan_shard_move_text_fallback_reads_canonical_ids[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansArchiveReaders::test_plan_shard_move_text_fallback_ignores_malformed_id
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansRefsReaders::test_read_id_accepts_canonical_and_rejects_malformed[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansRefsReaders::test_find_plan_by_id_finds_canonical_and_rejects_malformed[43bim-tox82|99mu2h] (2/2 PASSED)
    PASSED tests/test_artifact_id_lifecycle_readers.py::TestPlansRefsReaders::test_find_plan_by_id_text_fallback_dir_finds_id10
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_lifecycle_readers.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_lifecycle_readers.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_lifecycle_readers.py:
    58 passed in 1.87s (0 failed, 0 unlisted slow tests; pytestmark = pytest.mark.core)

    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_lifecycle_readers.py -> rg_exit=1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Observed evidence:
    ```text
    rg -n "is_valid_id6|ID6_RE|\[0-9a-z\]\{6\}" agent_workflows/specs.py agent_workflows/backlog.py agent_workflows/ipd_authoring.py agent_workflows/ipd_lifecycle.py agent_workflows/plans_index.py agent_workflows/plans_archive.py agent_workflows/plans_refs.py -> exit 1 (0 matches)
    pre-commit run ruff --files <8 work files> -> ruff: Passed
    pre-commit run ruff-format --files <8 work files> -> ruff-format: Passed
    ruff check --select E4,E7,E9,F <8 work files> -> All checks passed!
    ruff format --check <8 work files> -> 8 files already formatted
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11332 files checked.
    python3 -m pytest -v tests/test_artifact_id_lifecycle_readers.py tests/test_specs_verbs.py tests/test_backlog.py tests/test_backlog_log_format.py tests/test_ipd_authoring.py tests/test_ipd_lifecycle_cli.py tests/test_begin_dirty_gate_scope.py tests/test_plans_index.py tests/test_plans_archive.py tests/test_readers_record_modules.py -> 298 passed in 10.23s
    bare python3 -m pytest -> 3639 passed, 1 skipped, 11 warnings in 72.81s (0:01:12) (0 test failures; host core wall-time budget warning under load average 5.40 on 12 CPUs)
    aw suite (exit 0) -> 3639 passed, 1 skipped, 11 warnings in 57.89s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:47yek-wer64` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/66bit-yoh27.jsonl`, inspected with `aw show 66bit-yoh27`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 66bit-yoh27 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 66bit-yoh27 --apply` (never raw `git mv`).
