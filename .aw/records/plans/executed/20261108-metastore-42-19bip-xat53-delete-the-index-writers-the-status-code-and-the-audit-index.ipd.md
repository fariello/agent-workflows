---
id: 19bip-xat53
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/19bip-xat53.jsonl; use `aw show 19bip-xat53`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Delete the INDEX writers, the STATUS code and the audit index cache

> Written to .aw/system/workflows/technical-writing/technical-writing.md. Every obligation, exact identifier, quotation, evidence record, and lifecycle status is preserved.

## Concern

Spec `45xew-rij49` 4.5 says the SQLite cache REPLACES the `INDEX.{json,md}` files, `plans/STATUS.md` and `artifact_audit._INDEX_CACHE`. Once Order 41 (`64bot-hey12`) has removed every caller of the INDEX write path, the writers themselves, the dead STATUS renderer and the in-process audit cache are still in the package. Measured 2026-11-07 at `ac76110f4`: `rg -n "build_index_(json|md)|emit_index_(write|check)_result|DEFAULT_INDEX_LIMIT|_set_last_touched" agent_workflows` prints 50 lines in 7 files; 11 test modules import one of those symbols or `run_index`; `rg -n "render_status_index|write_index" agent_workflows` prints 6 lines; `rg -n "_INDEX_CACHE" agent_workflows tests` prints 29 lines (10 in `artifact_audit`, 19 in three test modules). Part 2 of the split of `99vep-riv91` (Order 11).

## Scope

FINISHING PART after the round-3 split (2026-11-09). `99vep-riv91` E-03 (INDEX writers), E-06 (STATUS code), E-07 (`_INDEX_CACHE`) and this plan's baseline E-01 now run in eight earlier parts: baseline `95man-vuv22` (Order 230); test retargets `29vik-tan23` (231) and `31yit-vuz29` (232); plans, research and prompts writers `50zav-nuz48` (233), `62yig-vex62` (234), `59rik-mod47` (235); STATUS renderer `60ver-fer14` (236); audit cache `79juq-xes15` (237). This plan keeps the one E-03 member shared by all three index modules, the `artifact_core.emit_index_write_result` and `emit_index_check_result` helpers (new id E-18), and the family-wide finish E-17. EXCLUDES: the aliases, regeneration calls and stale-index rules (Order 41, `64bot-hey12`); value writers, adapters and parsers (Orders 43 to 46); the AC-1 test, audit and documents (`99vep-riv91`); on-disk INDEX files and skip names (`45mih-hop53`).

## Goal

After the eight split parts, delete the last shared INDEX helpers in `artifact_core` and prove the family left no INDEX writer, STATUS renderer or audit index cache: `aw find` and the content drift rules keep working, and `aw check <type> --all` matches the `95man-vuv22` baseline.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Item ids E-01, E-03, E-06 and E-07 moved to the split parts named in `## Deferred` (round-3 split 2026-11-09). E-17 is kept; E-18 is new and carries E-03's `artifact_core` member. "The E-01 baseline" now means table F-29 of `95man-vuv22`, committed there because `.aw/state/` does not travel between lane worktrees.

PIN RULE (carried from `99vep-riv91`): E-18 deletes two helpers whose only callers were the three `run_index` functions; no test calls them directly (measured: `rg -n "emit_index_(write|check)_result" tests` prints nothing), so no module is pinned here.

### Task group 1: shared helpers and finish

- [x] E-18 In `agent_workflows/artifact_core.py`, delete `artifact_core.emit_index_write_result` and `artifact_core.emit_index_check_result`, whose only callers were the three `run_index` functions deleted by `50zav-nuz48`, `62yig-vex62` and `59rik-mod47`. Keep `artifact_core.emit_index_missing_dir_refusal` only if `rg -n "emit_index_missing_dir_refusal" agent_workflows` still shows a caller; otherwise delete it too.
  - Depends on: none
  - Expected outcome: `rg -n "emit_index_(write|check)_result" agent_workflows tests` prints nothing.
  - Execution state: performed

- [x] E-17 Finish: run `aw check plans --all --agent`, `aw check research --all --agent` and `aw check prompts --all --agent` (rule multisets equal the `95man-vuv22` F-29 baselines; any difference traced to a record changed in between), the family search `rg -n "build_index_(json|md)|emit_index_(write|check)_result|DEFAULT_INDEX_LIMIT|_set_last_touched|render_status_index|_INDEX_CACHE" agent_workflows tests`, the bare core gate `python3 -m pytest`, `aw ipd lint` on this plan, and `aw sanitize --agent`; commit through `aw commit 19bip-xat53 -- <paths>` with only Scope-Paths files, never `git add -A`, a bare `git add` or `git commit -a`; never push.
  - Depends on: E-18
  - Expected outcome: all runs pass; the family search prints nothing; every commit's `git show --stat` lists only Scope-Paths files (or paths justified at finalize).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/check_engine.py::check_content` calls `agent_workflows/plans_index.py::check_drift` and `agent_workflows/research_index.py::check_drift` (and, after Order 41, `agent_workflows/prompts_index.py::check_drift`), which host non-INDEX rules (F-04), so those functions survive with their INDEX classes removed.
- `agent_workflows/artifact_core.py::emit_index_check_result` and `agent_workflows/artifact_core.py::emit_index_write_result` are called only from the three `run_index` functions; `agent_workflows/artifact_core.py::emit_index_missing_dir_refusal` is a separate refusal helper and stays if any caller remains (check at execution).
- `agent_workflows/run_cli.py::write_index` writes the run ledger projection and is unrelated to INDEX manifests.
- Test data comes from ONE builder, `tests/record_builder.py` (`36koq-piq50`); core tests carry `pytestmark = pytest.mark.core`.
- Cite code by SYMBOL (`agent_workflows/module.py::function_or_symbol`) or by a quoted content string, with a line number only appended to one of those and never alone (advisory `IPD-C801`).

## Findings

Measured 2026-11-07 at `ac76110f4`. F-02, F-04 and F-10 are copied from `99vep-riv91`.

| Id | Evidence | Finding |
|---|---|---|
| F-02 | Writers: `plans_index.run_index` (`json_path.write_text`, `md_path.write_text`), `research_index.run_index`, `prompts_index.run_index`, `artifact_core.emit_index_write_result`. `plans.render_status_index` is reached only from `cli._run_plans` `if getattr(args, "write_index", False)`, and no parser defines `--write-index`. | E-03, E-06. |
| F-04 | Non-INDEX drift rules inside `check_drift` (see `64bot-hey12` F-04). | Kept by E-03. |
| F-10 | `artifact_audit._INDEX_CACHE: OrderedDict` with `_INDEX_CACHE_MAX = 8` inside `artifact_audit.build_index`; tests `tests/test_artifact_audit_index_cache.py` (6 lines), `tests/test_artifact_audit_cache_eviction.py` (7), `tests/test_artifact_audit_identity_staleness.py` (6). | E-07. |
| F-23 | `rg -c "build_index_(json|md)|emit_index_(write|check)_result|DEFAULT_INDEX_LIMIT|_set_last_touched" agent_workflows`: `plans_index` 14, `research_index` 15, `prompts_index` 14, `artifact_core` 2, `plans_archive` 2, `research_archive` 2, `ipd_lifecycle` 1. Test modules naming one of them or `run_index`: 11 (listed in E-03; `tests/test_orchestrator_retirement.py` names only `_refresh_plans_index_fail_loud`, owned by Order 41). | The archive writers were not in the original E-03 list; added here so no writer survives. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E18["1. Delete shared index helpers (E-18)<br/>agent_workflows/artifact_core.py::emit_index_write_result<br/>agent_workflows/artifact_core.py::emit_index_check_result<br/>agent_workflows/artifact_core.py::emit_index_missing_dir_refusal"]
    E17["2. Family validation and baseline check (E-17)<br/>aw check plans/research/prompts --all<br/>rg family search & python3 -m pytest"]

    E18 --> E17
```

1. After the eight split parts, delete the shared `artifact_core` helpers (E-18).
2. Validate the family against the `95man-vuv22` baseline and commit (E-17).

## Deferred / out of scope (with reason)

- Moved to 95man-vuv22 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-01 (baseline), committed as table F-29.
  - Carrier: 95man-vuv22
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-230-95man-vuv22-record-the-baseline-for-the-index-writer-deletion-family.ipd.md
- Moved to 29vik-tan23 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-03 test subset 1, `tests/test_index_write_agent_records.py` and `tests/test_index_check_agent_records.py`.
  - Carrier: 29vik-tan23
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-231-29vik-tan23-retarget-the-index-agent-record-tests-off-the-index-write-pa.ipd.md
- Moved to 31yit-vuz29 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-03 test subset 2, `tests/test_drift_rule_registration.py`, `tests/test_model_vocab.py`, `tests/test_research_priority.py`, `tests/test_research_unsafe_field.py`, `tests/test_research_set_assign_date_containment.py`.
  - Carrier: 31yit-vuz29
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md
- Moved to 50zav-nuz48 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-03 plans subset, `build_index_json`, `build_index_md`, `_set_last_touched`, `DEFAULT_INDEX_LIMIT` and `run_index` in `plans_index`, `plans_archive._refresh_index`, the `plans_index` `record_producers` entry, `tests/test_plans_index.py`.
  - Carrier: 50zav-nuz48
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-233-50zav-nuz48-delete-the-plans-index-writers-and-the-plans-archive-refresh.ipd.md
- Moved to 62yig-vex62 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-03 research subset, the same five symbols in `research_index`, the post-move refresh in `research_archive`, the `research_index` `record_producers` entry, `tests/test_research_index.py`.
  - Carrier: 62yig-vex62
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-234-62yig-vex62-delete-the-research-index-writers-and-the-research-archive-r.ipd.md
- Moved to 59rik-mod47 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-03 prompts subset, the same five symbols in `prompts_index`, `tests/test_prompts_index.py`. With the two test subsets, the three module subsets and E-18 here, this equals E-03's list.
  - Carrier: 59rik-mod47
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-235-59rik-mod47-delete-the-prompts-index-writers.ipd.md
- Moved to 60ver-fer14 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-06 (STATUS code).
  - Carrier: 60ver-fer14
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-236-60ver-fer14-delete-the-unreachable-status-renderer.ipd.md
- Moved to 79juq-xes15 (round-3 split 2026-11-09 per research 22weq-nix66 guidance): E-07 (`_INDEX_CACHE`).
  - Carrier: 79juq-xes15
  - Carrier-Evidence: .aw/records/plans/executed/20261109-metastore-237-79juq-xes15-delete-the-artifact-audit-in-process-index-cache.ipd.md
- Aliases, regeneration calls and stale-index rules.
  - Carrier: 64bot-hey12
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-41-64bot-hey12-make-the-typed-aw-index-spellings-aliases-and-stop-index-reg.ipd.md
- The residual inventory, the AC-1 test and audit, and the INDEX documents.
  - Carrier: 99vep-riv91
- Deleting the on-disk INDEX files and `plans/STATUS.md`, and the skip-name entries that protect scans from them.
  - Carrier: 45mih-hop53

## Scope check

- Over-scope: none.
- Under-scope: none known. Size after the round-3 split: 2 E-items, 1 work Scope-Path; the deletions live in the eight parts named in `## Deferred`.

## Required tests / validation

No module is retargeted here; the parts own their modules. Commands: `aw check <type> --all --agent`, the E-17 family search, `python3 -m pytest` (core gate), `aw sanitize --agent`. CONTRIBUTES to AC-9 (owned by `99vep-riv91`; final proof `45mih-hop53`).

## Spec / documentation sync

No spec change; implements part of `45xew-rij49` 4.5 and section 7 step 7.

## Open questions

### OQ-01: Should `plans_index`, `research_index` and `prompts_index` be renamed once they write no index?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Carried from `99vep-riv91` OQ-02. No. They still host `aw find` backends (`run_find`, `query`) and the F-04 content rules; renaming is churn the spec does not ask for and would widen this plan's diff across 17 importing modules. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-18 validates E-18
  - Required evidence: paste `rg -n "emit_index_(write|check)_result" agent_workflows tests` printing nothing, `rg -n "emit_index_missing_dir_refusal" agent_workflows` with its result (callers listed, or nothing and the function deleted), and the `git diff` hunk of `agent_workflows/artifact_core.py`.
  - Observed evidence:
    Commit `0528a5aa2` (attempt 2 lane `snin8q_attempt2`, run `run-20261124T201012Z-1437032`; brought forward unchanged from attempt 1's `6a8b09f28` on `aw/lane/19bip-xat53`, base `00c41aec9`). Re-checked in attempt 2 at lane HEAD `3d910132f`: both searches below still print nothing.
    `rg -n "emit_index_(write|check)_result" agent_workflows tests` printed nothing (rg exit 1).
    Before the edit, `rg -n "emit_index_missing_dir_refusal" agent_workflows` printed only its definition, `agent_workflows/artifact_core.py:1383:def emit_index_missing_dir_refusal(`, with no caller (the `prompts_index.run_index` caller was removed by `59rik-mod47`), so it was deleted too; after the edit the same search printed nothing (rg exit 1).
    `git show 0528a5aa2 -- agent_workflows/artifact_core.py` hunks (identical to `6a8b09f28`):
    ```text
    @@ -31,9 +31,7 @@ import tempfile
     from typing import (
         TYPE_CHECKING,
    -    Any,
         Callable,
    -    Dict,
         List,
    @@ -1198,276 +1196,6 @@ def drift_exit_code(drift: List[Drift]) -> int:
    -def emit_index_check_result(
    -def emit_index_write_result(
    -def emit_index_missing_dir_refusal(
    ```
    The second hunk removes the three functions whole (270 lines, from `def emit_index_check_result(` up to `def aggregate_index_results(`, which is kept). `Any` and `Dict` became unused and were removed (`python3 -m ruff check --select F agent_workflows/artifact_core.py`: "All checks passed!"). `aggregate_index_results` has no caller left either; it is outside E-18's named list and was left alone (filed as a backlog finding).
  - Result: pass

- [x] V-17 validates E-17
  - Required evidence: paste the output of `rg -n "build_index_(json|md)|emit_index_(write|check)_result|DEFAULT_INDEX_LIMIT|_set_last_touched|render_status_index|_INDEX_CACHE" agent_workflows tests` (empty); the three `aw check <type> --all --agent` rule multiset diffs against `95man-vuv22` F-29 (empty, or each difference traced); beside those, the bare `python3 -m pytest` summary line; `aw sanitize --agent` with zero `fail`; and `git show --stat` of every `aw commit 19bip-xat53` commit listing only Scope-Paths files.
  - Observed evidence:
    Family search `rg -n "build_index_(json|md)|emit_index_(write|check)_result|DEFAULT_INDEX_LIMIT|_set_last_touched|render_status_index|_INDEX_CACHE" agent_workflows tests` printed nothing (rg exit 1). Before this plan it printed one line, `tests/test_prompts_index.py:63:    def test_scan_and_build_index_json(self):`, a test `59rik-mod47` retargeted onto `prompts_index.scan_prompts` but left with a name matching `build_index_json`; it was renamed `test_scan_prompts_entries` (outside Scope-Paths, justified with `--scope-reason` at commit; `python3 -m pytest tests/test_prompts_index.py -q -o addopts=""`: `7 passed in 0.75s`).
    `aw check research --all --agent` exit 1, multiset identical to F-29: `35 adopted-without-consumer, 1 check.collisions-not-checked, 358 dangling-citation, 1 name-invalid, 30 stale-state-to-promote, 2 status-tier-mismatch, 4 unrecognized-model`.
    `aw check prompts --all --agent` exit 1, multiset identical to F-29: `1 check.collisions-not-checked, 6 check.name-nonconformant, 6 check.prompt-metadata-missing`.
    `aw check plans --all --agent` exit 1, multiset (after adding the `29vik-tan23` Carrier-Evidence line below):
    ```text
          1 check.collisions-not-checked
          1 check.ipd-dependency-findings-blocked
         32 check.lifecycle-transition-unvalidated
          1 check.plan-spec-link-missing
          1 check.scope-drift
          2 check.spec-criteria-uncovered
    ```
    Differences from F-29, each traced: (a) `check.lifecycle-transition-unvalidated` 41 -> 32. Replaying `check_engine._walk_plan_lifecycle_history` over the F-29 HEAD `0016badc0` copy of `pending/` gives the same 41; no current finding is new, and the 9 gone are plans still in `pending/` (`75yiv-tuq43`, `14wat-fiy61`, `39jug-vuj20`, `46zov-jok45`, `21can-vuh60`, `18qax-hay88`, `57kiy-mew14`, `56guz-dar85`, `28reh-guc14`) whose later `plan-review: harden <id6> (revisions applied)` commits (for example `ca4dc685d`, `7c2adad21`, `74d2255ff`) added validated transitions. (b) `check.scope-drift` +1 on this plan: the `tests/test_prompts_index.py` rename above, recorded with `--scope-reason` for finalize. (c) Before the Carrier-Evidence edit the run also showed `check.ipd-carrier-finished-unverified` on this plan for the `29vik-tan23` deferred row; the line was added and the finding is gone.
    Bare `python3 -m pytest`: `2894 passed, 1 skipped, 11 warnings in 119.75s (0:01:59)`; exit 1 comes only from the core-tier wall-time budget ("Core tier wall time: 74.52s exceeded budget of 30.00s." on a re-run, host load average 10.68), the same cause as the F-29 baseline; no test failed. The count is 4 below F-29's 2898 because `59rik-mod47` and earlier parts deleted INDEX-only tests after F-29 was recorded.
    `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,...,"checked":7168,"findings":0,...}`.
    Attempt 2 re-run at lane HEAD `3d910132f`: family search printed nothing (rg exit 1); the three `aw check <type> --all --agent` multisets are identical to the ones listed above (plans before this plan file's Carrier-Evidence line was re-applied showed the extra `check.ipd-carrier-finished-unverified`, gone after); `aw suite`: `2896 passed, 1 skipped, 11 warnings in 136.90s (0:02:16)`; `aw sanitize --agent`: `"outcome":"clean","exit":0,"checked":7169,"findings":0`; `aw ipd lint --phase pre-transition` on this plan: `conforming`.
    `git show --stat 0528a5aa2`: `agent_workflows/artifact_core.py | 272 ---`, `tests/test_prompts_index.py | 2 +-`, `2 files changed, 1 insertion(+), 273 deletions(-)` (the test path is the out-of-scope rename, justified with `--scope-reason`). `git show --stat 3d910132f`: `.aw/records/backlog/open/20261124-uncalledagg-01-20bif-duc90-aggregate-index-results-uncalled.backlog.md | 14 ++`, `1 file changed, 14 insertions(+)` (the defect-report carrier for the uncalled `aggregate_index_results`, justified with `--scope-reason`). This plan file is committed in a third `aw commit 19bip-xat53` commit inside Scope-Paths.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` is executed. Every deletion in the parts is pin-first. Stop safely if prerequisite index-writer deletions from `50zav-nuz48` (plans), `62yig-vex62` (research), or `59rik-mod47` (prompts) are absent or if callers of `emit_index_*` remain in `plans_index`, `research_index`, or `prompts_index`.

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or "clean up" another party's work.

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`).

Honesty rule: paste the ACTUAL summary lines; never claim a result you did not run.

Commits: only through `aw commit 19bip-xat53 -- <paths>` with only Scope-Paths files; never `git add -A`, a bare `git add` or `git commit -a`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize 19bip-xat53` (never a hand git mv), after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When aw oc run or aw agy run executes the plan, the runner performs the finalize; a hand executor runs aw ipd finalize 19bip-xat53 itself.
