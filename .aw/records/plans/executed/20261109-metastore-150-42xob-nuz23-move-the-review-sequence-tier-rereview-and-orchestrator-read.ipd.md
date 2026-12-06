---
id: 42xob-nuz23
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/42xob-nuz23.jsonl; use `aw show 42xob-nuz23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move the review sequence, tier, rereview and orchestrator readiness reads onto artifact_meta

> Written to `.aw/system/workflows/technical-writing/technical-writing.md`. Every obligation, exact identifier, quotation, evidence record, and lifecycle status is preserved.

## Concern

Split from `83cuk-dib25` (Order 36) in round 3 of the metastore re-split, per research `22weq-nix66` guidance: `83cuk-dib25` E-02 named 13 distinct units (seven modules and nine baseline modules) in one item. Spec `45xew-rij49` C5a requires every record module to read metadata through the cache. Measured 2026-11-07 at `ac76110f4`: `review_sequence` (13 sites in 5 functions), `review_tier` (3 in 1) and `review_rereview` (5 in 2) read through `ParsedDoc.meta_fields` and `ipd_schema.read_readiness`, and `orchestrator_readiness` (8 in 4) through `_BATCH_META_RE` and `meta_fields`.

## Scope

The review-sequence and orchestration subset of `83cuk-dib25` E-02, carried unchanged and divided by module family: `review_sequence`, `review_tier` and `review_rereview` (E-01); `orchestrator_readiness` (E-02). EXCLUDES: the review findings, audit and reviews modules (`68xam-maf19`); `production_checks`, `work_cmd` and `artifact_adopt` (`37bac-vix63`, Order 154); the WRITE half of `review_sequence.restore_pre_s7_plan` (`91hud-fer47` E-04 via prerequisite `22mik-mep48`); the workflow-history text grammar in `review_sequence.count_verdict_bearing_entries` and `restore_pre_s7_plan` (`88buf-paq34` E-02, Order 291); the residual audit (kept in `83cuk-dib25`).

## Goal

The review sequence, review tier, re-review and orchestrator readiness modules read plan metadata only through `artifact_meta.read`, `artifact_meta.query`, and `artifact_meta.resolve` (or `artifact_meta.read_text` for in-memory snapshots), with each move pinned before and after.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

The pin-first rule of `33reh-nuq85` applies (carried from `30foh-yen29` through `83cuk-dib25`): BEFORE the edit, a behavioral test pins the reader's current observable behavior and runs green on the unmodified code; AFTER the edit, the same test runs unchanged. Ensure `.aw/state/30foh-yen29/` exists (`mkdir -p .aw/state/30foh-yen29`) and save each item's per-test outcome list under the gitignored `.aw/state/30foh-yen29/` (`mkdir -p .aw/state/30foh-yen29 && python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 -rA <modules> | grep -E "^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) " | sed -E 's/ - .*//' | sort > .aw/state/30foh-yen29/<file>`) before the move and into the matching after file after it. Run a new module's `-k` selection as its own command. Tests go in `tests/test_readers_review_modules.py` (created by `68xam-maf19`, retaining `pytestmark = pytest.mark.core`); none reads production source.

Stop conditions (unsafe conditions, not scope questions): stop and report without editing production code if `artifact_meta.read_text` (from `83buh-hej55` via `33reh-nuq85`), `artifact_meta.restore_legacy_snapshot` (from `91hud-fer47` via `22mik-mep48`), `artifact_meta.source_path` or `State.id_derived` (from `26jom-vux12` via `80xut-tec30`), or `tests/test_readers_review_modules.py` (from `68xam-maf19`) is absent, or if an unmergeable concurrent edit touches a `- Scope-Paths:` file.

Commit through `aw commit 42xob-nuz23 -- <each changed path>`, one commit per item allowed, never `git add -A`, a bare `git add` or `git commit -a`. Never push.

### Task group 1: sequence and orchestration modules

- [x] E-01 (carried from `83cuk-dib25` E-02, review-sequence subset) Pin, then move, the in-memory snapshot metadata reads in `review_sequence` (`structural_diff`, `check_S5`, `verdict_outputs`, `restore_pre_s7_plan` pre-pass status and readiness reads, and `check_S7`), `review_tier` (`tier_facts`) and `review_rereview` (`rereview_triggers` and `check_limit_s7`) onto `artifact_meta.read_text` (`record_type="ipd"`), preserving every function's string signature and behavior per D-1 to D-3 below. Prerequisite `91hud-fer47` E-04 (via `22mik-mep48`) already routes the write half of `restore_pre_s7_plan` through `artifact_meta.restore_legacy_snapshot` (emitting no `set readiness` event); keep that write delegation intact, and leave the `history_block` calls in `count_verdict_bearing_entries` and `restore_pre_s7_plan` for `88buf-paq34` E-02. Pin in `tests/test_readers_review_modules.py` and run `tests/test_review_sequence.py`, `tests/test_review_sequence_runner.py`, `tests/test_review_tier.py` and `tests/test_review_rereview.py` green before and after (outcome lists `E-12a-before.txt`/`E-12a-after.txt`).
  - Depends on: none
  - Expected outcome: all four baseline modules and the new `sequence`, `tier` and `rereview` pinning tests pass before and after with an empty outcome-list diff; none of the three production modules contains a `^-` metadata regex call or reads `meta_fields` or `read_readiness`.
  - Execution state: performed

- [x] E-02 (carried from `83cuk-dib25` E-02, orchestration subset) Pin, then move, `orchestrator_readiness` (`resolve_all_set_memberships`, `review_readiness` and `run_coverage`) onto `artifact_meta.query`, `artifact_meta.resolve` and `artifact_meta.read` (with `artifact_meta.source_path` for cached paths and `artifact_meta.read_text` as the untracked-file fallback per D-3), and delete `_BATCH_META_RE`. Pin in `tests/test_readers_review_modules.py` and run `tests/test_orchestrator_readiness.py` green before and after (outcome lists `E-12b-before.txt`/`E-12b-after.txt`).
  - Depends on: E-01
  - Expected outcome: `tests/test_orchestrator_readiness.py` and the new `orchestrator` pinning tests pass before and after with an empty outcome-list diff; `orchestrator_readiness` defines no `_BATCH_META_RE`, contains no `^-` metadata regex call, and reads no `meta_fields`.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

Carried from `83cuk-dib25` Step 0 and prerequisite metastore plans:

- Interface names: `artifact_meta.read(id6) -> State`, `artifact_meta.history(id6)`, `artifact_meta.query(...)`, and `artifact_meta.resolve(path_or_id6)` from `96jav-hug94`; `artifact_meta.source_path` and `State.id_derived` from `26jom-vux12` (via `80xut-tec30`); `artifact_meta.restore_legacy_snapshot` from `91hud-fer47` (via `22mik-mep48`); `artifact_meta.read_text(text, *, record_type=None) -> State` (added by `83buh-hej55` via `33reh-nuq85`) and decision D-1 from `33reh-nuq85`.
- Markdown body structure (`exec_leaves`, `valid_leaves`, `open_questions`, `h2`, `orchestrator_row_conformance`) stays in `ipd_lint.parse` per `45xew-rij49` N3; only plan metadata reads move here.
- Cite code by SYMBOL (`module.function`), never a bare line number (advisory `IPD-C801`).

## Findings

Carried from `83cuk-dib25` (measured 2026-11-07 at `ac76110f4`, re-verified 2026-11-14 at `537a13f3e`):

| Id | Evidence | Finding |
|---|---|---|
| F-02 | AST pass over `rg` hits of each module's reader symbols (`meta_fields`, `read_readiness(`, `_BATCH_META_RE`, plus the `^-` regex pattern): `review_sequence` 13 reader sites in 5 functions (`review_sequence.structural_diff` 4, `review_sequence.check_S5` 1, `review_sequence.verdict_outputs` 2, `review_sequence.restore_pre_s7_plan` 4 reads plus 2 writer regexes moved by `91hud-fer47` E-04, `review_sequence.check_S7` 2; `review_sequence.count_verdict_bearing_entries` has 0 bullet-metadata sites and calls `plan_readiness.history_block`, owned by `88buf-paq34` E-02); `review_tier` 3 sites in 1 function (`review_tier.tier_facts`); `review_rereview` 5 sites in 2 functions (`review_rereview.rereview_triggers` 4, `review_rereview.check_limit_s7` 1); `orchestrator_readiness` 8 sites across module scope and 3 functions (`orchestrator_readiness._BATCH_META_RE`, `orchestrator_readiness.resolve_all_set_memberships`, `orchestrator_readiness.review_readiness` 3, `orchestrator_readiness.run_coverage` 2) | E-01 moves 8 functions across 3 snapshot-reading modules; E-02 moves 3 functions and deletes `_BATCH_META_RE` in `orchestrator_readiness`. |

Size (round 3): measured with `ipd_schema.count_named_units`, each item names at most 7 distinct units; 5 work Scope-Paths.

READER LEDGER (this part's subset of the `83cuk-dib25` row, copied from `30foh-yen29`):

| Reader | Prior behavior | Pinning test | After |
|---|---|---|---|
| `review_sequence`, `review_tier`, `review_rereview` | `ParsedDoc.meta_fields` and `ipd_schema.read_readiness` over snapshot strings | `tests/test_readers_review_modules.py`, `tests/test_review_sequence.py`, `tests/test_review_sequence_runner.py`, `tests/test_review_tier.py`, `tests/test_review_rereview.py` | `artifact_meta.read_text(text, record_type="ipd")` (`D-1`, `D-2`, `D-3`) |
| `orchestrator_readiness` | `_BATCH_META_RE` header scan and `ParsedDoc.meta_fields` reads | `tests/test_readers_review_modules.py`, `tests/test_orchestrator_readiness.py` | `artifact_meta.query`, `resolve`, `read`, and `source_path` (`read_text` fallback, `D-3`) |

## Behavior decisions (kept or changed behavior, 4.3)

- D-1 (canonical plan status, copied from `30foh-yen29` through `83cuk-dib25`, whose text is authoritative). KEPT: PLAN records return the canonical normalized status (`plans.normalize_status` of the first token); every other type keeps its raw single-token status. Single-token plan statuses checked by `review_sequence` (`draft`, `to-review`, `reviewed`, `approved`) match `State.status` directly. Recommendation strength: strong.
- D-2 (`State` field mapping and snapshot invariants in `E-01`). KEPT: all eight `E-01` functions accept in-memory `str` snapshots, call `artifact_meta.read_text(text, record_type="ipd")`, and preserve their pure string signatures and never-raising fallbacks on empty or headerless text (`tests/test_review_tier.py::test_tier_facts_empty_and_no_metadata`). `review_tier.tier_facts` reads `Kind` from `state.fields.get("plan_role")`, `Set` from `state.set_id or state.fields.get("set")`, and `Scope-Paths` from `state.fields.get("scope_paths")` while preserving its `TODO`-prefix exclusion (`None` when absent or `TODO`-prefixed). `review_rereview.rereview_triggers` compares `state.fields.get("scope_paths")` and `state.fields.get("item_dependencies")`; `check_limit_s7`, `verdict_outputs`, `restore_pre_s7_plan`, and `check_S7` read `state.fields.get("readiness")` and `state.status`. `review_sequence.structural_diff` maps `State` attributes and fields back to canonical IPD bullet names (including `"Priority"`, `"Kind"`, `"Scope-Paths"`, `"Item-Dependencies"`, `"Status"`, `"Readiness"`, `"Review-Depth"`, `"Set"`, `"Order"`, `"Id"`, plus any unmapped legacy bullets carried on the `read_text` result) so diagnostic messages such as `Front-matter field 'Priority' changed...` (`tests/test_review_sequence.py::test_structural_diff`) remain unchanged. Recommendation strength: strong.
- D-3 (id-less records, cached paths and untracked targets in `E-01` and `E-02`). KEPT: when `getattr(state, "id_derived", False)` is true (`26jom-vux12` D-3), the file declares no `- Id:`. `review_sequence.check_S5` treats a derived `state.id6` as absent so its `check_engine._read_item_id` and `'pln001'` fallbacks still run on id-less review snippets, and `orchestrator_readiness.resolve_all_set_memberships` skips `id_derived` rows (matching today's `if not id6: continue`). `resolve_all_set_memberships` calls `artifact_meta.query(type="ipd", project_context=artifact_meta.legacy_context(root))` (which scans both `.aw/records/plans` and `.agents/plans` after `26jom-vux12`) and maps stored paths back to `Path` via `artifact_meta.source_path`. `orchestrator_readiness.review_readiness` and `run_coverage` resolve tracked plans via `artifact_meta.resolve` and `artifact_meta.read`, falling back to `artifact_meta.read_text(text, record_type="ipd")` for untracked paths outside the cache roots, and keep `_ipd_lint.parse(text)` only for body structure (`45xew-rij49` N3). Recommendation strength: strong.

## Proposed changes (ordered, validatable)

1. Pin current snapshot-reader behavior in `tests/test_readers_review_modules.py`, capture `.aw/state/30foh-yen29/E-12a-before.txt`, move the metadata reads in `agent_workflows/review_sequence.py`, `agent_workflows/review_tier.py`, and `agent_workflows/review_rereview.py` onto `artifact_meta.read_text`, and verify an empty `E-12a` outcome-list diff (E-01).
2. Pin current orchestration-reader behavior in `tests/test_readers_review_modules.py`, capture `.aw/state/30foh-yen29/E-12b-before.txt`, move `agent_workflows/orchestrator_readiness.py` (`resolve_all_set_memberships`, `review_readiness`, `run_coverage`) onto `artifact_meta.query`, `resolve`, `read`, and `source_path` (`read_text` fallback), delete `_BATCH_META_RE`, and verify an empty `E-12b` outcome-list diff (E-02).

```mermaid
flowchart TD
    Prereq["Prerequisites executed: 33reh-nuq85 (read_text), 80xut-tec30 (26jom-vux12 source_path + id_derived), 22mik-mep48 (91hud-fer47 restore_legacy_snapshot), 68xam-maf19 (test_readers_review_modules.py)"] --> Pin1["E-01: Pin snapshot readers and save E-12a-before.txt"]
    Pin1 --> Move1["E-01: Move review_sequence, review_tier, review_rereview metadata reads onto artifact_meta.read_text"]
    Move1 --> Gate1["V-01: Verify empty E-12a diff, pinning tests PASSED, and zero ^- regex hits"]
    Gate1 --> Pin2["E-02: Pin orchestrator_readiness readers and save E-12b-before.txt"]
    Pin2 --> Move2["E-02: Move resolve_all_set_memberships, review_readiness, run_coverage onto query/resolve/read and delete _BATCH_META_RE"]
    Move2 --> Gate2["V-02: Verify empty E-12b diff, orchestrator pinning tests PASSED, zero ^- regex hits, and core pytest gate"]
```

E-02 runs after E-01 so both steps extend `tests/test_readers_review_modules.py` sequentially with separate before/after baseline diffs (`E-12a` then `E-12b`).

## Deferred / out of scope (with reason)

- The WRITE half of `review_sequence.restore_pre_s7_plan` (moved onto `artifact_meta.restore_legacy_snapshot` before this plan executes).
  - Carrier: 91hud-fer47, 22mik-mep48
  - Carrier-Evidence: .aw/records/plans/executed/20261107-metastore-21-91hud-fer47-add-the-phase-b-legacy-writer-and-move-the-runner-writer-hel.ipd.md
- Moving the workflow-history text grammar calls (`plan_readiness.history_block`) in `review_sequence.count_verdict_bearing_entries` and `review_sequence.restore_pre_s7_plan` onto Order 290's `artifact_meta` text entry point.
  - Carrier: 88buf-paq34
- The residual audit of these modules.
  - Carrier: 83cuk-dib25

## Scope check

- Over-scope: none.
- Under-scope: none known. This part carries the review-sequence and orchestration subset of `83cuk-dib25` E-02 unchanged; the production-check, work and adoption subset is in `37bac-vix63`, and together they equal the original list.

## Required tests / validation

Tests added to `tests/test_readers_review_modules.py` (`pytestmark = pytest.mark.core`). Commands: every baseline module named in E-01 and E-02 (`tests/test_review_sequence.py`, `tests/test_review_sequence_runner.py`, `tests/test_review_tier.py`, `tests/test_review_rereview.py`, `tests/test_orchestrator_readiness.py`), the bare core gate `python3 -m pytest`, and `aw sanitize --agent`.

## Spec / documentation sync

No spec change. Implements the review-sequence and orchestration part of `45xew-rij49` C5a.

## Open questions

### OQ-01: How was the `83cuk-dib25` E-02 module list partitioned?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: By module family: the four review and orchestration modules (which read plan readiness and review state) here, and the three record-shaped readers (`production_checks`, `work_cmd`, `artifact_adopt`) in `37bac-vix63`. The nine baseline modules follow their modules. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `diff .aw/state/30foh-yen29/E-12a-before.txt .aw/state/30foh-yen29/E-12a-after.txt` (outcome lists of `tests/test_review_sequence.py tests/test_review_sequence_runner.py tests/test_review_tier.py tests/test_review_rereview.py`) printing nothing, `python3 -m pytest -o addopts="" -v tests/test_readers_review_modules.py -k "sequence or tier or rereview"` all PASSED, and the empty output of `rg -n "re\.\w+\(\s*r?[\"'](\(\?m\))?\^-|meta_fields|read_readiness\(" agent_workflows/review_sequence.py agent_workflows/review_tier.py agent_workflows/review_rereview.py`.
  - Observed evidence: `diff .aw/state/30foh-yen29/E-12a-before.txt .aw/state/30foh-yen29/E-12a-after.txt` exited 0 with empty output (39/39 baseline outcomes PASSED before and after across `tests/test_review_sequence.py`, `tests/test_review_sequence_runner.py`, `tests/test_review_tier.py`, `tests/test_review_rereview.py`). `python3 -m pytest -o addopts="" -v tests/test_readers_review_modules.py -k "sequence or tier or rereview"` ran green before and after: `TestReviewRereviewReaders::test_rereview_triggers_scope_paths_item_deps_and_empty_inputs PASSED`, `TestReviewRereviewReaders::test_rereview_check_limit_s7_readiness_case_and_blocking_oq PASSED`, `TestReviewTierReaders::test_tier_facts_reads_kind_set_scope_paths_and_todo_exclusion PASSED`, `TestReviewSequenceReaders::test_sequence_structural_diff_front_matter_and_body_invariants PASSED`, `TestReviewSequenceReaders::test_sequence_check_s7_readiness_status_and_exhausted_repair PASSED`, `TestReviewSequenceReaders::test_sequence_check_s5_declared_id_and_idless_fallback PASSED`, `TestReviewSequenceReaders::test_sequence_verdict_outputs_and_restore_pre_s7_plan PASSED` (`7 passed, 12 deselected in 0.27s`). `rg -n "re\.\w+\(\s*r?[\"'](\(\?m\))?\^-|meta_fields|read_readiness\(" agent_workflows/review_sequence.py agent_workflows/review_tier.py agent_workflows/review_rereview.py` printed nothing (exit 1, zero matches).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `diff .aw/state/30foh-yen29/E-12b-before.txt .aw/state/30foh-yen29/E-12b-after.txt` (outcome list of `tests/test_orchestrator_readiness.py`) printing nothing, `python3 -m pytest -o addopts="" -v tests/test_readers_review_modules.py -k orchestrator` all PASSED, and the empty output of `rg -n "re\.\w+\(\s*r?[\"'](\(\?m\))?\^-|_BATCH_META_RE|meta_fields" agent_workflows/orchestrator_readiness.py`.
  - Observed evidence: `diff .aw/state/30foh-yen29/E-12b-before.txt .aw/state/30foh-yen29/E-12b-after.txt` exited 0 with empty output (24/24 baseline outcomes PASSED before and after in `tests/test_orchestrator_readiness.py`). `python3 -m pytest -o addopts="" -v tests/test_readers_review_modules.py -k orchestrator` ran green before and after: `TestOrchestratorReadinessReaders::test_orchestrator_run_coverage_filters_orchestrators_and_reports_json PASSED`, `TestOrchestratorReadinessReaders::test_orchestrator_resolve_all_set_memberships_and_skips_idless PASSED`, `TestOrchestratorReadinessReaders::test_orchestrator_review_readiness_tracked_and_untracked_plans PASSED` (`3 passed, 19 deselected in 1.72s`; full `tests/test_readers_review_modules.py`: `22 passed in 4.88s`). `rg -n "re\.\w+\(\s*r?[\"'](\(\?m\))?\^-|_BATCH_META_RE|meta_fields" agent_workflows/orchestrator_readiness.py` printed nothing (exit 1, zero matches). Core gate `aw suite`: `2725 passed, 1 skipped, 11 warnings in 156.44s (0:02:36)`. `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":7068,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every `- Item-Dependencies:` edge (`33reh-nuq85`, `80xut-tec30`, `24rin-mum75`, `96jav-hug94`, `22mik-mep48`, `68xam-maf19`) is executed. Apply the stop conditions in the checklist preamble if any prerequisite symbol or test module is absent.

Shared-checkout safety: other agents and humans may work concurrently in this repository; never revert, stage, commit, discard, or reformat changes outside this plan's edits, and stop and report if a concurrent edit to a `- Scope-Paths:` file cannot be safely combined.

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`). Every reader move is pin-first, and any existing test assertion edited after a move must be named in `## Behavior decisions`.

Honesty rule: run the named modules, `python3 -m pytest` (core gate), and `aw sanitize --agent`, and paste the ACTUAL summary lines; never claim a result you did not run.

Commits: commit only through `aw commit 42xob-nuz23 -- <paths>`; never `git add -A`, a bare `git add` or `git commit -a`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 42xob-nuz23` itself.
